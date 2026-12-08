"""
Scripted walkthrough of the "Lernort-Analyse" over the GeoQB MCP server.

Connects to the MCP server over stdio, exactly as an agent host would, and plays
through the analysis an agent with the role in geoqb-mcp/agents/lernort-analyst.md
would do: pick layers from the catalog, build a stack for a city, check the data,
find and describe the best areas, compare two profiles and score candidate
meeting points.

The output is a narrated transcript in Markdown: what the agent wants to know,
which tool it calls with which arguments, and a compact rendering of the answer.
Nothing in the transcript is made up: every number and name comes from a tool
answer of this run. The narration is German because the audience is.

Usage (after demo/start.sh):
    geoqb-mcp/.venv/bin/python demo/mcp/lernort_walkthrough.py
    geoqb-mcp/.venv/bin/python demo/mcp/lernort_walkthrough.py > my-run.md
    geoqb-mcp/.venv/bin/python demo/mcp/lernort_walkthrough.py --cleanup
"""
import argparse
import asyncio
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent.parent
KEY_FILE = ROOT / "demo" / ".data" / "api-key"

CITY = "Erfurt"
CENTER_LAT, CENTER_LON = 50.9787, 11.0328
RADIUS_KM = 6

# What the agent picks from the catalog: (catalog id, German layer name, weight, why).
# Schools and childcare are in the same catalog topic but are left out on purpose:
# the role asks for the layers that matter for the question, not for all of them.
LAYER_CHOICES = [
    ("libraries", "Bibliotheken", 1.0, "offene Lernorte mit Publikum"),
    ("higher_education", "Hochschulen", 1.0, "Lehrende und Studierende"),
    ("adult_education", "Erwachsenenbildung", 1.0, "VHS, Sprach- und Musikschulen"),
    ("community_spaces", "Nachbarschaftszentren", 1.0, "Zugang zu Menschen im Quartier"),
    ("maker_and_coworking", "Makerspaces und Coworking", 1.0, "Praktiker und Initiativen"),
    ("museums_and_culture", "Museen und Kultur", 0.5, "Kulturorte als Lernanlass"),
    ("cafes", "Cafés", 0.5, "Orte, an denen man sich treffen kann"),
    ("public_transport", "ÖPNV-Haltestellen", 0.5, "Erreichbarkeit für die Gruppe"),
]

# Two teams with different priorities. Weights refer to catalog ids and are
# translated to layer ids once the layers exist.
PROFILES = {
    "wissenschaft": {
        "description": "Team, das akademische Partner sucht: Hochschulen, "
        "Bibliotheken, Museen.",
        "weights": {
            "higher_education": 3,
            "libraries": 2,
            "museums_and_culture": 1,
            "maker_and_coworking": 1,
            "public_transport": 1,
        },
    },
    "nachbarschaft": {
        "description": "Team, das Kontakte im Quartier sucht: "
        "Nachbarschaftszentren, Erwachsenenbildung, Cafés.",
        "weights": {
            "community_spaces": 3,
            "adult_education": 2,
            "libraries": 1,
            "cafes": 1,
            "public_transport": 1,
        },
    },
}

# Candidate meeting points. Coordinates are approximate and were set by hand
# (checked against the names of nearby stops in a built stack); they are an
# input of the demo, not a result of GeoQB.
CANDIDATES = [
    {"label": "Hauptbahnhof", "lat": 50.9725, "lon": 11.0380},
    {"label": "Anger", "lat": 50.9773, "lon": 11.0355},
    {"label": "Domplatz", "lat": 50.9776, "lon": 11.0235},
    {"label": "Campus Universität (Nordhäuser Str.)", "lat": 50.9905, "lon": 11.0105},
    {"label": "Fachhochschule (Altonaer Str.)", "lat": 50.9853, "lon": 11.0423},
    {"label": "Rieth (Erfurt-Nord)", "lat": 51.0050, "lon": 11.0161},
]

BUILD_WAIT_ROUNDS = 6  # each round waits up to 120 seconds inside the tool
MIN_AREA_DISTANCE_M = 900  # top cells closer than this count as the same area


class ToolFailed(Exception):
    """A tool call returned an error. The message is what the agent would see."""


def out(text: str = "") -> None:
    print(text, flush=True)


def step(number: int, title: str) -> None:
    out()
    out(f"## {number}. {title}")
    out()


def agent(text: str) -> None:
    """What the agent is thinking or wants to know."""
    out(f"**Agent:** {text}")
    out()


def note(text: str) -> None:
    out(f"> {text}")
    out()


def table(header: List[str], rows: List[List[Any]]) -> None:
    out("| " + " | ".join(header) + " |")
    out("|" + "|".join("---" for _ in header) + "|")
    for row in rows:
        # A pipe inside a cell would split it, also inside a code span
        cells = ["–" if v is None else str(v).replace("|", "\\|") for v in row]
        out("| " + " | ".join(cells) + " |")
    out()


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371000 * math.asin(math.sqrt(a))


class Walkthrough:
    def __init__(self, client: Client, cleanup: bool):
        self.client = client
        self.cleanup = cleanup
        self.stack_id: Optional[str] = None
        # catalog id -> layer summary, for layers that are part of the stack
        self.layers: Dict[str, dict] = {}
        self.catalog: Dict[str, dict] = {}
        self.dropped: List[str] = []
        self.provenance: Optional[dict] = None
        self.calls = 0

    async def call(self, tool: str, arguments: Dict[str, Any], show_args=True) -> dict:
        """Call a tool, print the call, return the structured answer."""
        if show_args:
            shown = json.dumps(arguments, ensure_ascii=False)
            out(f"→ `{tool}` `{shown}`")
        else:
            out(f"→ `{tool}`")
        out()
        self.calls += 1
        result = await self.client.call_tool(tool, arguments)
        if result.is_error:
            message = result.content[0].text if result.content else "unknown error"
            raise ToolFailed(f"{tool}: {message}")
        data = result.structured_content
        if data is None:
            data = json.loads(result.content[0].text)
        if isinstance(data, dict) and data.get("provenance", {}).get("source"):
            self.provenance = data["provenance"]
        return data

    def report_not_ready(self, data: dict) -> None:
        """Say so when an answer was computed without some of the layers."""
        for item in data.get("layers_not_ready") or []:
            note(
                f"Hinweis aus der Antwort: Schicht „{item['name']}“ "
                f"({item['status']}) fehlt in diesem Ergebnis."
            )

    def name_of(self, layer_id: str) -> str:
        for layer in self.layers.values():
            if layer["layer_id"] == layer_id:
                return layer["name"]
        return layer_id

    # -- steps ---------------------------------------------------------------

    async def tools(self) -> None:
        step(1, "Was kann der Server?")
        agent("Ich sehe mir an, welche Werkzeuge mir der GeoQB-Server anbietet.")
        listed = await self.client.list_tools()
        names = [tool.name for tool in listed.tools]
        out(f"→ MCP `tools/list`: {len(names)} Werkzeuge")
        out()
        out(", ".join(f"`{name}`" for name in names))
        out()

    async def search(self) -> None:
        step(2, "Katalog durchsuchen")
        agent(
            "Welche fertigen Schichten gibt es zum Thema Lernen? Ich frage den "
            "Katalog, statt OpenStreetMap-Tags zu raten."
        )
        data = await self.call("geoqb_search_tags", {"topic": "learning"})
        self._show_catalog(data)
        agent(
            "Für die Planung einer Lernreise brauche ich außerdem Treffpunkte und "
            "Erreichbarkeit."
        )
        for query in ("cafe", "haltestelle"):
            data = await self.call("geoqb_search_tags", {"query": query})
            self._show_catalog(data)

    def _show_catalog(self, data: dict) -> None:
        rows = []
        for entry in data["entries"]:
            self.catalog[entry["id"]] = entry
            rows.append(
                [
                    entry["id"],
                    entry["label"],
                    f"`{json.dumps(entry['tags'])}`",
                    entry["polarity"],
                    entry["reach_m"],
                    entry["max_count"],
                ]
            )
        table(["id", "Bezeichnung", "Tags", "Polarität", "reach_m", "max_count"], rows)

    async def create(self) -> None:
        step(3, "Stapel anlegen")
        agent(
            f"Ich lege einen Stapel für {CITY} an: Zentrum {CENTER_LAT}, {CENTER_LON}, "
            f"Radius {RADIUS_KM} km. Das deckt das Stadtgebiet ohne die äußeren "
            "Ortsteile ab."
        )
        data = await self.call(
            "geoqb_create_stack",
            {
                "name": f"Lernorte {CITY}",
                "center_lat": CENTER_LAT,
                "center_lon": CENTER_LON,
                "radius_km": RADIUS_KM,
                "resolution": 9,
                "description": "Lernort-Analyse: Wo erreicht das Team Menschen und "
                "Einrichtungen für Lernreisen?",
            },
        )
        self.stack_id = data["stack_id"]
        out(
            f"Stapel `{data['stack_id']}` angelegt: „{data['name']}“, "
            f"H3-Auflösung {data['resolution']}."
        )
        out()

    async def add_layer(self, catalog_id: str) -> None:
        entry = self.catalog[catalog_id]
        _, name, weight, _ = next(c for c in LAYER_CHOICES if c[0] == catalog_id)
        data = await self.call(
            "geoqb_add_layer",
            {
                "stack_id": self.stack_id,
                "name": name,
                "tags": entry["tags"],
                "polarity": entry["polarity"],
                "weight": weight,
                "reach_m": entry["reach_m"],
                "max_count": entry["max_count"],
            },
        )
        self.layers[catalog_id] = data

    async def add_layers(self) -> None:
        step(4, "Schichten hinzufügen")
        agent(
            "Ich wähle die Schichten, die für die Frage zählen, und übernehme Tags, "
            "Reichweite und max_count aus dem Katalog. Schulen und Kitas lasse ich "
            "weg: Sie sind für Lernreisen mit Erwachsenen selten Ansprechpartner. "
            "Kultur, Cafés und ÖPNV gewichte ich halb, weil sie die Reise stützen, "
            "aber nicht ihr Ziel sind."
        )
        table(
            ["Schicht", "Gewicht", "Warum"],
            [[name, weight, why] for _, name, weight, why in LAYER_CHOICES],
        )
        for catalog_id, name, _, _ in LAYER_CHOICES:
            if catalog_id not in self.catalog:
                note(f"„{name}“ steht nicht im Katalog und wird ausgelassen.")
                self.dropped.append(name)
                continue
            await self.add_layer(catalog_id)
        out(f"{len(self.layers)} Schichten angelegt, der Aufbau läuft im Hintergrund.")
        out()

    async def wait_for_build(self) -> dict:
        """Wait until no layer is pending or processing. Returns the stack."""
        started = time.monotonic()
        stack: dict = {}
        for round_number in range(BUILD_WAIT_ROUNDS):
            stack = await self.call(
                "geoqb_get_stack", {"stack_id": self.stack_id, "wait_seconds": 120}
            )
            if stack["ready"]:
                break
            building = [
                layer["name"]
                for layer in stack["layers"]
                if layer["status"] in ("pending", "processing")
            ]
            out(
                f"Nach {round(time.monotonic() - started)} s noch im Aufbau: "
                + ", ".join(building)
            )
            out()
        out(f"Wartezeit: {round(time.monotonic() - started)} s.")
        out()
        return stack

    def _show_build(self, stack: dict) -> None:
        table(
            ["Schicht", "Status", "Objekte", "Fehlermeldung"],
            [
                [
                    layer["name"],
                    layer["status"],
                    layer["feature_count"],
                    (layer["error_message"] or "")[:300] or None,
                ]
                for layer in stack["layers"]
            ],
        )

    async def build(self) -> None:
        step(5, "Auf den Aufbau warten")
        agent(
            "Ich warte mit `wait_seconds`, statt in einer Schleife nachzufragen. "
            "Die Daten kommen von einem öffentlichen Overpass-Server; das kann "
            "dauern oder scheitern."
        )
        stack = await self.wait_for_build()
        self._show_build(stack)

        failed = [layer for layer in stack["layers"] if layer["status"] == "failed"]
        if failed:
            agent(
                "Fehlgeschlagene Schichten füge ich genau einmal erneut hinzu. Die "
                "alte Schicht entferne ich vorher, damit sie nicht doppelt im "
                "Stapel steht."
            )
            for layer in failed:
                catalog_id = next(
                    cid
                    for cid, known in self.layers.items()
                    if known["layer_id"] == layer["layer_id"]
                )
                await self.call(
                    "geoqb_remove_layer",
                    {"stack_id": self.stack_id, "layer_id": layer["layer_id"]},
                )
                await self.add_layer(catalog_id)
            stack = await self.wait_for_build()
            self._show_build(stack)

        # Keep what was built, name what was not.
        by_id = {layer["layer_id"]: layer for layer in stack["layers"]}
        for catalog_id in list(self.layers):
            current = by_id.get(self.layers[catalog_id]["layer_id"])
            if current and current["status"] == "completed":
                self.layers[catalog_id] = current
            else:
                name = self.layers.pop(catalog_id)["name"]
                self.dropped.append(name)
                status = current["status"] if current else "unbekannt"
                note(
                    f"Schicht „{name}“ ist nicht verfügbar (Status: {status}). "
                    "Die Analyse läuft ohne sie weiter; alle folgenden Ergebnisse "
                    "enthalten sie nicht."
                )
        if not self.layers:
            raise ToolFailed(
                "Keine einzige Schicht konnte aufgebaut werden. Die Datenquelle "
                "ist vermutlich nicht erreichbar; siehe demo/mcp/README.md."
            )
        if not self.dropped:
            out("Alle Schichten sind aufgebaut.")
            out()

    async def stats(self) -> None:
        step(6, "Sind die Schichten plausibel gefüllt?")
        agent(
            "Bevor ich Fragen stelle, prüfe ich, wie viel in jeder Schicht steckt. "
            "Eine fast leere Schicht kann heißen: selten vor Ort, falsche Tags oder "
            "Lücken in OpenStreetMap."
        )
        data = await self.call("geoqb_layer_stats", {"stack_id": self.stack_id})
        self.report_not_ready(data)
        rows = []
        for layer in data["layers"]:
            values = ", ".join(f"{v['tag']} ({v['count']})" for v in layer["top_values"])
            rows.append(
                [
                    layer["name"],
                    layer["feature_count"],
                    layer["cells_with_features"],
                    f"{layer['coverage'] * 100:.1f} %",
                    values,
                ]
            )
        table(["Schicht", "Objekte", "Zellen", "Abdeckung", "häufigste Werte"], rows)
        note(
            "Die Zahl der Objekte umfasst auch einen Rand von mindestens 2 km um "
            "das Gebiet (in den Ecken mehr). Er wird mitgeladen, damit Orte am "
            "Rand auch Einrichtungen knapp außerhalb sehen."
        )
        thin = [layer["name"] for layer in data["layers"] if layer["feature_count"] < 10]
        if thin:
            agent(
                "Dünn besetzt (unter 10 Objekte): "
                + ", ".join(thin)
                + ". Ich nutze diese Schichten, lese ihre Aussagen aber vorsichtig: "
                "Hier entscheidet ein einzelner Eintrag in OpenStreetMap über das "
                "Ergebnis."
            )

    async def top_cells(self) -> List[dict]:
        step(7, "Wo häufen sich Lernorte?")
        agent(
            "Ich lasse die Zellen um die Einrichtungen bewerten und hole die "
            "besten 30. Benachbarte Zellen beschreiben dieselbe Gegend, deshalb "
            "fasse ich Zellen zusammen, "
            f"die weniger als {MIN_AREA_DISTANCE_M} m auseinanderliegen."
        )
        data = await self.call(
            "geoqb_top_cells", {"stack_id": self.stack_id, "limit": 30, "order": "best"}
        )
        self.report_not_ready(data)
        out(f"{data['cells_evaluated']} Zellen bewertet. Die besten zehn:")
        out()
        table(
            ["Rang", "Zelle", "Lage", "Score", "stärkste Beiträge (Potenzial 0 bis 1)"],
            [
                [
                    rank,
                    f"`{cell['h3_index']}`",
                    f"{cell['lat']:.4f}, {cell['lon']:.4f}",
                    cell["score"],
                    self._top_contributions(cell["breakdown"]),
                ]
                for rank, cell in enumerate(data["cells"][:10], start=1)
            ],
        )

        areas: List[dict] = []
        for cell in data["cells"]:
            if all(
                haversine_m(cell["lat"], cell["lon"], a["lat"], a["lon"])
                >= MIN_AREA_DISTANCE_M
                for a in areas
            ):
                areas.append(cell)
            if len(areas) == 3:
                break
        out(
            f"Daraus ergeben sich {len(areas)} getrennte Gegenden unter den besten "
            f"{len(data['cells'])} Zellen:"
        )
        out()
        table(
            ["Gegend", "Lage", "Score"],
            [
                [chr(65 + i), f"{a['lat']:.4f}, {a['lon']:.4f}", a["score"]]
                for i, a in enumerate(areas)
            ],
        )
        if len(areas) == 1:
            note(
                "Alle 30 besten Zellen liegen in einer einzigen Gegend. Der "
                "Standard-Score bevorzugt also klar einen Ort."
            )
        return areas

    def _top_contributions(self, breakdown: List[dict], count: int = 3) -> str:
        ranked = sorted(breakdown, key=lambda b: abs(b["contribution"]), reverse=True)
        return ", ".join(
            f"{b['name']} {b['potential']}" for b in ranked[:count] if b["potential"]
        )

    async def describe(self, areas: List[dict]) -> List[dict]:
        step(8, "Was ist dort tatsächlich?")
        agent(
            "Ein Score ist nur eine Zahl. Ich sehe mir an, welche Einrichtungen im "
            "Umkreis von 600 m um jede Gegend liegen, mit Namen und Link."
        )
        described = []
        for i, area in enumerate(areas):
            out(f"### Gegend {chr(65 + i)} ({area['lat']:.4f}, {area['lon']:.4f})")
            out()
            data = await self.call(
                "geoqb_describe_location",
                {
                    "stack_id": self.stack_id,
                    "lat": area["lat"],
                    "lon": area["lon"],
                    "radius_m": 600,
                },
            )
            self.report_not_ready(data)
            rows = []
            for layer in data["layers"]:
                nearest = "; ".join(
                    f"[{f['name'] or 'ohne Namen'}]({f['osm_url']}) {f['distance_m']} m"
                    for f in layer["nearest"]
                )
                rows.append([layer["name"], layer["count"], nearest or None])
            table(["Schicht", "Anzahl in 600 m", "die drei nächsten"], rows)
            described.append({"area": area, "layers": data["layers"]})
        return described

    async def profiles(self) -> None:
        step(9, "Zwei Teams, zwei Blickwinkel")
        agent(
            "Nicht jedes Team sucht dasselbe. Ich lege zwei Profile an. Ein Profil "
            "ersetzt die Gewichte der Schichten; was es nicht nennt, zählt für "
            "dieses Profil nicht."
        )
        for name, profile in PROFILES.items():
            weights = {
                self.layers[cid]["layer_id"]: weight
                for cid, weight in profile["weights"].items()
                if cid in self.layers
            }
            readable = {
                self.layers[cid]["name"]: weight
                for cid, weight in profile["weights"].items()
                if cid in self.layers
            }
            missing = [
                next(c[1] for c in LAYER_CHOICES if c[0] == cid)
                for cid in profile["weights"]
                if cid not in self.layers
            ]
            out(f"Profil `{name}`: {profile['description']}")
            out()
            out(f"Gewichte: `{json.dumps(readable, ensure_ascii=False)}`")
            out()
            if missing:
                note(
                    f"Im Profil `{name}` fehlen nicht aufgebaute Schichten: "
                    + ", ".join(missing)
                )
            await self.call(
                "geoqb_set_profile",
                {
                    "stack_id": self.stack_id,
                    "name": name,
                    "weights": weights,
                    "description": profile["description"],
                },
            )

        agent("Wo sind sich die beiden Profile uneinig?")
        name_a, name_b = list(PROFILES)
        data = await self.call(
            "geoqb_compare_profiles",
            {
                "stack_id": self.stack_id,
                "profile_a": name_a,
                "profile_b": name_b,
                "limit": 3,
            },
        )
        self.report_not_ready(data)
        out(
            f"{data['cells_evaluated']} Zellen verglichen. Korrelation der beiden "
            f"Karten: {data['correlation']}, mittlere Abweichung: "
            f"{data['mean_absolute_difference']}, größte Abweichung: "
            f"{data['max_absolute_difference']}."
        )
        out()
        rows = []
        for favored, key in (
            (name_a, "cells_where_a_scores_higher"),
            (name_b, "cells_where_b_scores_higher"),
        ):
            for cell in data[key]:
                rows.append(
                    [
                        favored,
                        f"{cell['lat']:.4f}, {cell['lon']:.4f}",
                        cell["score_a"],
                        cell["score_b"],
                        cell["difference"],
                    ]
                )
        table(
            ["bevorzugt von", "Lage", f"Score {name_a}", f"Score {name_b}", "Differenz"],
            rows,
        )

        agent("Und wo liegt für jedes Profil die beste Gegend?")
        for name in PROFILES:
            data = await self.call(
                "geoqb_top_cells",
                {"stack_id": self.stack_id, "limit": 1, "profile": name},
            )
            cell = data["cells"][0]
            out(
                f"Beste Zelle für `{name}`: {cell['lat']:.4f}, {cell['lon']:.4f}, "
                f"Score {cell['score']} "
                f"({self._top_contributions(cell['breakdown'])})."
            )
            out()

    async def candidates(self) -> None:
        step(10, "Konkrete Treffpunkte vergleichen")
        agent(
            "Das Team hat Treffpunkte im Kopf. Ich bewerte sie einmal mit den "
            "Gewichten der Schichten und einmal je Profil. Die Koordinaten der "
            "Treffpunkte sind von Hand gesetzt und nur ungefähr."
        )
        scores: Dict[str, Dict[str, float]] = {c["label"]: {} for c in CANDIDATES}
        best_breakdown: Dict[str, str] = {}
        for profile in (None, *PROFILES):
            arguments: Dict[str, Any] = {
                "stack_id": self.stack_id,
                "locations": CANDIDATES,
            }
            if profile:
                arguments["profile"] = profile
            data = await self.call(
                "geoqb_score_locations", arguments, show_args=profile is None
            )
            if profile:
                out(f"(wie oben, zusätzlich `\"profile\": \"{profile}\"`)")
                out()
            self.report_not_ready(data)
            for location in data["locations"]:
                scores[location["label"]][profile or "standard"] = location["score"]
                if profile is None:
                    best_breakdown[location["label"]] = self._top_contributions(
                        location["breakdown"]
                    )
        columns = ["standard", *PROFILES]
        ordered = sorted(scores, key=lambda label: scores[label]["standard"], reverse=True)
        table(
            ["Treffpunkt", *[f"Score {c}" for c in columns], "stärkste Beiträge (standard, Potenzial 0 bis 1)"],
            [
                [label, *[scores[label][c] for c in columns], best_breakdown[label]]
                for label in ordered
            ],
        )
        for column in columns:
            winner = max(scores, key=lambda label: scores[label][column])
            out(f"- Bester Treffpunkt `{column}`: {winner} ({scores[winner][column]})")
        out()
        note(
            "Zur Einordnung der Zahlen: Der Score liegt zwischen -1 und 1. Eine "
            "einzelne Einrichtung direkt am Ort ergibt bei max_count 3 nur 0,571; "
            "Werte um 0,5 sind also bereits hoch. Entfernungen sind Luftlinie."
        )

    def summary(self, described: List[dict]) -> None:
        step(11, "Was der Agent dem Team sagen würde")
        out(
            "Diese Zusammenfassung ist mechanisch aus den Antworten oben erzeugt. "
            "Ein echter Agent würde sie ausformulieren; die Fakten wären dieselben."
        )
        out()
        for i, item in enumerate(described):
            area = item["area"]
            out(
                f"**Gegend {chr(65 + i)}** ({area['lat']:.4f}, {area['lon']:.4f}), "
                f"Score {area['score']}. Ausgangspunkte für eine Kontaktaufnahme:"
            )
            out()
            listed = 0
            for layer in item["layers"]:
                # Cafés and stops support a visit but are no contacts.
                if layer["name"] in ("Cafés", "ÖPNV-Haltestellen"):
                    continue
                for feature in layer["nearest"]:
                    if feature["name"]:
                        out(
                            f"- {feature['name']} ({layer['name']}, "
                            f"{feature['distance_m']} m): {feature['osm_url']}"
                        )
                        listed += 1
            if not listed:
                out("- keine benannte Einrichtung im Umkreis von 600 m")
            out()

        out("**Was diese Analyse nicht beurteilen kann:**")
        out()
        out(
            "- GeoQB zeigt, wo Einrichtungen liegen. Ob dort jemand an einer "
            "Zusammenarbeit interessiert ist, ist nicht bekannt. Die Listen sind "
            "Ausgangspunkte für die Kontaktaufnahme, keine Partnerlisten."
        )
        out(
            "- OpenStreetMap ist stellenweise lückenhaft. Eine fehlende Einrichtung "
            "heißt nicht, dass es sie nicht gibt."
        )
        out(
            "- Entfernungen sind Luftlinie; Wege, Barrieren und Öffnungszeiten sind "
            "nicht berücksichtigt."
        )
        out(
            "- Die Gewichte der Schichten und Profile sind Annahmen dieses "
            "Drehbuchs, keine gemessenen Präferenzen."
        )
        if self.dropped:
            out(
                "- Nicht aufgebaut und deshalb in keinem Ergebnis enthalten: "
                + ", ".join(self.dropped)
                + "."
            )
        out()
        if self.provenance:
            out(
                f"**Quelle:** {self.provenance['source']}. "
                f"**Lizenz:** {self.provenance['license']}."
            )
            fetched = sorted(
                layer["fetched_at"]
                for layer in self.provenance["layers"]
                if layer.get("fetched_at")
            )
            if fetched:
                out()
                out(f"Daten abgerufen zwischen {fetched[0]} und {fetched[-1]} (UTC).")
        out()

    async def finish(self) -> None:
        if not self.stack_id:
            return
        if self.cleanup:
            out("Aufräumen (`--cleanup`):")
            out()
            await self.call("geoqb_delete_stack", {"stack_id": self.stack_id})
        else:
            out(
                f"Der Stapel `{self.stack_id}` bleibt bestehen, damit das Team ihn "
                "weiter befragen kann."
            )
            out()

    async def run(self) -> None:
        await self.tools()
        await self.search()
        await self.create()
        await self.add_layers()
        await self.build()
        await self.stats()
        areas = await self.top_cells()
        described = await self.describe(areas)
        await self.profiles()
        await self.candidates()
        self.summary(described)
        await self.finish()


def server_parameters() -> StdioServerParameters:
    port = os.environ.get("GEOQB_DEMO_PORT", "8000")
    api_url = os.environ.get("GEOQB_API_URL", f"http://127.0.0.1:{port}")
    api_key = os.environ.get("GEOQB_API_KEY", "")
    if not api_key and KEY_FILE.exists():
        api_key = KEY_FILE.read_text().strip()
    if not api_key:
        sys.exit(
            "No API key found. Run demo/start.sh first (it writes demo/.data/api-key) "
            "or set GEOQB_API_KEY."
        )
    return StdioServerParameters(
        # The interpreter running this script has the MCP SDK and the server installed.
        command=sys.executable,
        args=["-m", "geoqb_mcp.server"],
        env={"GEOQB_API_URL": api_url, "GEOQB_API_KEY": api_key},
    )


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="delete the stack at the end (default: keep it for follow-up questions)",
    )
    options = parser.parse_args()

    params = server_parameters()
    started = time.monotonic()
    out(f"# Lernort-Analyse {CITY}: ein Agent arbeitet mit GeoQB über MCP")
    out()
    out(
        f"Lauf vom {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC gegen "
        f"{params.env['GEOQB_API_URL']}. Jeder Schritt ist ein echter Werkzeugaufruf "
        "über MCP (stdio); die Zahlen und Namen stammen aus den Antworten."
    )

    async with Client(params, read_timeout_seconds=200) as client:
        walkthrough = Walkthrough(client, options.cleanup)
        try:
            await walkthrough.run()
        except ToolFailed as exc:
            out()
            out(f"**Abbruch:** {exc}")
            out()
            out(
                "Ist die API gestartet (`demo/start.sh`)? Hinweise zu Störungen der "
                "Datenquelle stehen in `demo/mcp/README.md`."
            )
            return 1
        out("---")
        out()
        out(
            f"{walkthrough.calls} Werkzeugaufrufe in "
            f"{round(time.monotonic() - started)} s."
        )
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
