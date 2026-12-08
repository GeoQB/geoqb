"""
Shared helpers for the scripted GeoQB demos in this directory.

A demo connects to the GeoQB MCP server over stdio, exactly as an agent host
would, and prints a narrated transcript in Markdown: what the agent wants to
know, which tool it calls with which arguments, and a compact rendering of the
answer. Nothing in a transcript is made up; every number and name comes from a
tool answer of that run. The narration is German because the audience is.
"""
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, TextIO

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent.parent
KEY_FILE = ROOT / "demo" / ".data" / "api-key"

CITY = "Erfurt"
CENTER_LAT, CENTER_LON = 50.9787, 11.0328
RADIUS_KM = 6

BUILD_WAIT_ROUNDS = 6  # each round waits up to 120 seconds inside the tool

_stream: TextIO = sys.stdout


def set_output(stream: TextIO) -> None:
    """Send the transcript somewhere else than stdout."""
    global _stream
    _stream = stream


class ToolFailed(Exception):
    """A tool call returned an error. The message is what the agent would see."""


def out(text: str = "") -> None:
    print(text, file=_stream, flush=True)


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


def km_from_center(lat: float, lon: float) -> float:
    """Distance of a point from the center of the demo area, in km."""
    return haversine_m(CENTER_LAT, CENTER_LON, lat, lon) / 1000


def distinct_areas(cells: List[dict], count: int, min_distance_m: float) -> List[dict]:
    """The first cells of a ranked list that lie apart from each other."""
    areas: List[dict] = []
    for cell in cells:
        if all(
            haversine_m(cell["lat"], cell["lon"], a["lat"], a["lon"]) >= min_distance_m
            for a in areas
        ):
            areas.append(cell)
        if len(areas) == count:
            break
    return areas


def contributions(breakdown: List[dict], count: int = 3) -> str:
    """The layers that move a score most, with their potential (0 to 1)."""
    ranked = sorted(breakdown, key=lambda b: abs(b["contribution"]), reverse=True)
    return ", ".join(
        f"{b['name']} {'−' if b['weight'] < 0 else ''}{b['potential']}"
        for b in ranked[:count]
        if b["potential"]
    )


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
        # The interpreter running the demo has the MCP SDK and the server installed.
        command=sys.executable,
        args=["-m", "geoqb_mcp.server"],
        env={"GEOQB_API_URL": api_url, "GEOQB_API_KEY": api_key},
    )


class Demo:
    """One stack and the tool calls made on it."""

    def __init__(self, client: Client, cleanup: bool = False):
        self.client = client
        self.cleanup = cleanup
        self.stack_id: Optional[str] = None
        self.catalog: Dict[str, dict] = {}
        # key -> layer summary, for layers that are built
        self.layers: Dict[str, dict] = {}
        self.specs: Dict[str, dict] = {}
        self.dropped: List[str] = []
        self.provenance: Optional[dict] = None
        self.calls = 0

    # -- plumbing ------------------------------------------------------------

    async def call(self, tool: str, arguments: Dict[str, Any], shown: str = "") -> dict:
        """Call a tool, print the call, return the structured answer.

        shown replaces the printed arguments, for long or repeated ones.
        """
        printed = shown or f"`{json.dumps(arguments, ensure_ascii=False)}`"
        out(f"→ `{tool}` {printed}")
        out()
        self.calls += 1
        result = await self.client.call_tool(tool, arguments)
        if result.is_error:
            message = result.content[0].text if result.content else "unknown error"
            raise ToolFailed(f"{tool}: {message}")
        data = result.structured_content
        if data is None:
            data = json.loads(result.content[0].text)
        if isinstance(data, dict) and data.get("provenance", {}).get("layers"):
            self.provenance = data["provenance"]
            for item in data.get("layers_not_ready") or []:
                note(
                    f"Hinweis aus der Antwort: Schicht „{item['name']}“ "
                    f"({item['status']}) fehlt in diesem Ergebnis."
                )
        return data

    def id(self, key: str) -> str:
        return self.layers[key]["layer_id"]

    def has(self, *keys: str) -> bool:
        return all(key in self.layers for key in keys)

    def weights(self, by_key: Dict[str, float]) -> Dict[str, float]:
        """Translate {layer key: weight} to {layer id: weight}, built layers only."""
        return {self.id(k): w for k, w in by_key.items() if k in self.layers}

    def readable(self, by_key: Dict[str, float]) -> str:
        named = {self.layers[k]["name"]: w for k, w in by_key.items() if k in self.layers}
        return f"`{json.dumps(named, ensure_ascii=False)}`"

    # -- compose and build ---------------------------------------------------

    async def load_catalog(self) -> None:
        data = await self.call("geoqb_search_tags", {})
        for entry in data["entries"]:
            self.catalog[entry["id"]] = entry
        out(
            f"{data['count']} fertige Schichtdefinitionen in den Themen "
            + ", ".join(data["topics"])
            + "."
        )
        out()

    async def create_stack(self, name: str, description: str) -> None:
        data = await self.call(
            "geoqb_create_stack",
            {
                "name": name,
                "center_lat": CENTER_LAT,
                "center_lon": CENTER_LON,
                "radius_km": RADIUS_KM,
                "resolution": 9,
                "description": description,
            },
        )
        self.stack_id = data["stack_id"]
        out(f"Stapel `{data['stack_id']}` angelegt: „{data['name']}“.")
        out()

    def _layer_arguments(self, spec: dict) -> dict:
        entry = self.catalog.get(spec.get("catalog", ""), {})
        arguments = {
            "stack_id": self.stack_id,
            "name": spec["name"],
            "tags": spec.get("tags") or entry["tags"],
            "polarity": spec.get("polarity") or entry.get("polarity", "positive"),
            "weight": spec.get("weight", 1.0),
            "reach_m": spec.get("reach_m") or entry.get("reach_m"),
            "max_count": spec.get("max_count") or entry.get("max_count", 3),
        }
        value_tag = spec.get("value_tag") or entry.get("value_tag")
        if value_tag:
            arguments["value_tag"] = value_tag
        return arguments

    async def add_layers(self, specs: List[dict]) -> None:
        """Add layers. A spec names a catalog entry or brings its own tags."""
        table(
            ["Schicht", "Herkunft", "Tags", "Gewicht", "Warum"],
            [
                [
                    spec["name"],
                    f"Katalog `{spec['catalog']}`" if spec.get("catalog") else "eigene Tags",
                    f"`{json.dumps(spec.get('tags') or self.catalog[spec['catalog']]['tags'])}`",
                    ("−" if spec.get("polarity") == "negative" else "")
                    + str(spec.get("weight", 1.0)),
                    spec.get("why", ""),
                ]
                for spec in specs
            ],
        )
        for spec in specs:
            self.specs[spec["key"]] = spec
            arguments = self._layer_arguments(spec)
            brief = {k: v for k, v in arguments.items() if k not in ("stack_id", "tags")}
            self.layers[spec["key"]] = await self.call(
                "geoqb_add_layer",
                arguments,
                shown=f"„{spec['name']}“ `{json.dumps(brief, ensure_ascii=False)}`",
            )

    async def _wait(self) -> dict:
        started = time.monotonic()
        stack: dict = {}
        for _ in range(BUILD_WAIT_ROUNDS):
            stack = await self.call(
                "geoqb_get_stack",
                {"stack_id": self.stack_id, "wait_seconds": 120},
                shown="`{\"wait_seconds\": 120}`",
            )
            if stack["ready"]:
                break
        out(f"Wartezeit: {round(time.monotonic() - started)} s.")
        out()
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
        return stack

    async def build(self) -> None:
        """Wait for the build, retry failed layers once, drop what still fails."""
        stack = await self._wait()
        failed = [layer for layer in stack["layers"] if layer["status"] == "failed"]
        if failed:
            agent(
                "Fehlgeschlagene Schichten entferne ich und füge sie genau einmal "
                "erneut hinzu."
            )
            for layer in failed:
                key = next(k for k, v in self.layers.items() if v["layer_id"] == layer["layer_id"])
                await self.call(
                    "geoqb_remove_layer",
                    {"stack_id": self.stack_id, "layer_id": layer["layer_id"]},
                    shown=f"„{layer['name']}“",
                )
                self.layers[key] = await self.call(
                    "geoqb_add_layer",
                    self._layer_arguments(self.specs[key]),
                    shown=f"„{layer['name']}“ (wie oben)",
                )
            stack = await self._wait()

        by_id = {layer["layer_id"]: layer for layer in stack["layers"]}
        for key in list(self.layers):
            current = by_id.get(self.layers[key]["layer_id"])
            if current and current["status"] == "completed":
                self.layers[key] = current
            else:
                name = self.layers.pop(key)["name"]
                self.dropped.append(name)
                note(
                    f"Schicht „{name}“ ist nicht verfügbar "
                    f"(Status: {current['status'] if current else 'unbekannt'}). "
                    "Die Analyse läuft ohne sie weiter."
                )
        if not self.layers:
            raise ToolFailed(
                "Keine einzige Schicht konnte aufgebaut werden. Die Datenquelle "
                "ist vermutlich nicht erreichbar; siehe demo/mcp/README.md."
            )

    def require(self, *keys: str) -> None:
        """Stop when a layer the demo cannot do without was not built."""
        missing = [self.specs[k]["name"] for k in keys if k not in self.layers]
        if missing:
            raise ToolFailed(
                "Ohne diese Schicht(en) ist die Frage nicht zu beantworten: "
                + ", ".join(missing)
            )

    async def stats(self) -> Dict[str, dict]:
        data = await self.call("geoqb_layer_stats", {"stack_id": self.stack_id}, shown="")
        table(
            ["Schicht", "Objekte", "Zellen mit Objekten", "häufigste Werte"],
            [
                [
                    layer["name"],
                    layer["feature_count"],
                    layer["cells_with_features"],
                    ", ".join(f"{v['tag']} ({v['count']})" for v in layer["top_values"][:3]),
                ]
                for layer in data["layers"]
            ],
        )
        note(
            "Die Objektzahlen umfassen einen Rand von mindestens 2 km um das "
            "Gebiet (in den Ecken mehr). Er wird mitgeladen, damit Orte am Rand "
            "auch Einrichtungen knapp außerhalb sehen."
        )
        return {layer["layer_id"]: layer for layer in data["layers"]}

    # -- ask -----------------------------------------------------------------

    async def describe(self, lat: float, lon: float, radius_m: float) -> List[dict]:
        data = await self.call(
            "geoqb_describe_location",
            {"stack_id": self.stack_id, "lat": lat, "lon": lon, "radius_m": radius_m},
            shown=f"`{{\"lat\": {lat}, \"lon\": {lon}, \"radius_m\": {radius_m}}}`",
        )
        return data["layers"]

    async def near(self, lat: float, lon: float, stops_key: str = "oepnv") -> str:
        """Name a point by the nearest named stop within 500 m, from the stack itself."""
        if stops_key not in self.layers:
            return f"{lat:.4f}, {lon:.4f}"
        data = await self.client.call_tool(
            "geoqb_describe_location",
            {"stack_id": self.stack_id, "lat": lat, "lon": lon, "radius_m": 500},
        )
        self.calls += 1
        if data.is_error:
            return f"{lat:.4f}, {lon:.4f}"
        # Not every answer carries structured content; the text always does
        parsed = data.structured_content or json.loads(data.content[0].text)
        layers = parsed.get("layers", [])
        for layer in layers:
            if layer["layer_id"] == self.id(stops_key):
                for feature in layer["nearest"]:
                    if feature["name"]:
                        return f"nahe Haltestelle {feature['name']} ({feature['distance_m']} m)"
        return f"{lat:.4f}, {lon:.4f} (keine benannte Haltestelle in 500 m)"

    @staticmethod
    def nearest_text(layer: dict, count: int = 3) -> Optional[str]:
        return (
            "; ".join(
                f"[{f['name'] or 'ohne Namen'}]({f['osm_url']}) {f['distance_m']} m"
                for f in layer["nearest"][:count]
            )
            or None
        )

    # -- wrap up -------------------------------------------------------------

    def limits(self, number: int, specific: List[str]) -> None:
        step(number, "Was diese Analyse nicht beurteilen kann")
        for line in specific:
            out(f"- {line}")
        out(
            "- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. "
            "Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt."
        )
        out("- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.")
        out(
            "- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses "
            "Drehbuchs, keine gemessenen Präferenzen."
        )
        if self.dropped:
            out(
                "- Nicht aufgebaut und deshalb in keinem Ergebnis enthalten: "
                + ", ".join(self.dropped)
                + "."
            )
        out()
        if self.provenance and self.provenance.get("source"):
            out(
                f"**Quelle:** {self.provenance['source']}. "
                f"**Lizenz:** {self.provenance['license']}."
            )
            out()

    async def finish(self) -> None:
        if not self.stack_id:
            return
        if self.cleanup:
            await self.call("geoqb_delete_stack", {"stack_id": self.stack_id})
        else:
            out(f"Der Stapel `{self.stack_id}` bleibt für Anschlussfragen bestehen.")
            out()


async def run(title: str, intro: str, scenario, cleanup: bool) -> int:
    """Run one scenario function against a fresh MCP connection."""
    params = server_parameters()
    started = time.monotonic()
    out(f"# {title}")
    out()
    out(intro)
    out()
    out(
        f"Lauf vom {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC gegen "
        f"{params.env['GEOQB_API_URL']}, Gebiet: {CITY}, {RADIUS_KM} km um das Zentrum. "
        "Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen "
        "und Namen stammen aus den Antworten."
    )
    async with Client(params, read_timeout_seconds=200) as client:
        demo = Demo(client, cleanup)
        try:
            await scenario(demo)
            await demo.finish()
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
        out(f"{demo.calls} Werkzeugaufrufe in {round(time.monotonic() - started)} s.")
    return 0
