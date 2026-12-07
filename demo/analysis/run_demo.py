"""
Demo of GeoQB's location models on real OpenStreetMap data.

Builds one stack for a city and runs the three models on it:

1. Potential score with profiles: where is it good for whom?
2. Two-step floating catchment area: is there enough supply, where is it short?
3. Huff model: who wins which share, what would a new site capture?

The stack stays in the demo account, so an agent connected through .mcp.json
can keep asking questions about it. Running the script again reuses the stack
and its layers, with the data of their first build.

Usage (after demo/start.sh):
    geoqb-api/.venv/bin/python demo/analysis/run_demo.py > demo/analysis/report.md

The API is http://127.0.0.1 on the port in GEOQB_DEMO_PORT (default 8000), as
in demo/start.sh. Another address can be given as the first argument.
"""
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent.parent
API_URL = (
    sys.argv[1]
    if len(sys.argv) > 1
    else f"http://127.0.0.1:{os.environ.get('GEOQB_DEMO_PORT', '8000')}"
)
BASE = f"{API_URL}/api/v1"

STACK = {
    "name": "Demo Erfurt",
    "description": "Demo stack for potential, supply-demand and market-share models",
    "center_lat": 50.9787,
    "center_lon": 11.0328,
    "radius_km": 6,
    "resolution": 9,
}

# Catalog entries to load as layers
LAYERS = [
    "libraries",
    "community_spaces",
    "cafes",
    "public_transport",
    "childcare",
    "playgrounds_and_sports",
    "nightlife",
    "pharmacies",
    "supermarkets",
    "residential_buildings",
]

# Profiles: weight per catalog entry, -10 (repels) to 10 (attracts).
# These weights are assumptions for the demo, not measured preferences.
PROFILES = {
    "familie": {
        "description": "Familie mit kleinen Kindern",
        "weights": {
            "childcare": 9,
            "playgrounds_and_sports": 8,
            "libraries": 5,
            "public_transport": 5,
            "supermarkets": 4,
            "pharmacies": 3,
            "cafes": 2,
            "nightlife": -7,
        },
    },
    "studierende": {
        "description": "Studierende",
        "weights": {
            "libraries": 8,
            "public_transport": 8,
            "nightlife": 7,
            "cafes": 6,
            "supermarkets": 4,
            "community_spaces": 2,
        },
    },
    "lernreise": {
        "description": "Team, das Kontakte für Lernreisen sucht",
        "weights": {
            "community_spaces": 9,
            "libraries": 8,
            "public_transport": 6,
            "cafes": 4,
        },
    },
}


# The API loads layers at least this far beyond the area (AREA_BUFFER_KM, 2 km
# by default; more in the corners of the loaded square). Supply-demand and huff
# count demand only inside the area.
MARGIN_KM = 2

# The new supermarket site is picked among this many of the worst supplied cells
CANDIDATE_POOL = 25


def log(message: str) -> None:
    """Progress goes to stderr, the report to stdout."""
    print(message, file=sys.stderr, flush=True)


def km_from_center(lat: float, lon: float) -> float:
    """Straight-line distance from the center of the area, in km."""
    p1, p2 = math.radians(STACK["center_lat"]), math.radians(lat)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1)
        * math.cos(p2)
        * math.sin(math.radians(lon - STACK["center_lon"]) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(a))


def fetch_times(layers: dict) -> str:
    """When the OpenStreetMap data of the built layers was fetched, in UTC."""
    times = sorted(
        datetime.fromisoformat(layer["metadata"]["fetched_at"])
        for layer in layers.values()
        if layer["status"] == "completed"
        and (layer.get("metadata") or {}).get("fetched_at")
    )
    if not times:
        return ""
    first, last = times[0], times[-1]
    if f"{first:%d.%m.%Y %H:%M}" == f"{last:%d.%m.%Y %H:%M}":
        return f"am {first:%d.%m.%Y %H:%M} UTC"
    return f"zwischen {first:%d.%m.%Y %H:%M} und {last:%d.%m.%Y %H:%M} UTC"


def client() -> httpx.Client:
    key_file = ROOT / "demo" / ".data" / "api-key"
    if not key_file.exists():
        sys.exit("No API key found. Run demo/start.sh first.")
    return httpx.Client(
        base_url=BASE, headers={"X-API-Key": key_file.read_text().strip()}, timeout=300
    )


def call(c: httpx.Client, method: str, path: str, **kwargs):
    response = c.request(method, path, **kwargs)
    if response.status_code >= 400:
        sys.exit(f"{method} {path} failed: {response.status_code} {response.text[:300]}")
    return response.json() if response.content else None


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def ensure_stack(c: httpx.Client) -> dict:
    for workspace in call(c, "GET", "/workspaces"):
        if workspace["name"] == STACK["name"]:
            log(f"Reusing stack {workspace['id']}")
            return workspace
    log("Creating stack")
    return call(c, "POST", "/workspaces", json=STACK)


def ensure_layers(c: httpx.Client, stack_id: str) -> dict:
    """Build the layers; returns {catalog id: layer} for those that completed."""
    entries = {
        entry["id"]: entry for entry in call(c, "GET", "/catalog/tags")["entries"]
    }
    by_name = {}

    for attempt in range(3):
        layers = call(c, "GET", f"/workspaces/{stack_id}/layers")
        by_name = {layer["name"]: layer for layer in layers}

        # A failed layer is removed and requested again
        for catalog_id in LAYERS:
            entry = entries[catalog_id]
            # Demand (where people live) feeds supply-demand and huff; with weight 1
            # it would lead every score without a profile.
            weight = 0 if entry["topic"] == "demand" else 1.0
            existing = by_name.get(entry["label"])
            if existing and existing["status"] == "failed":
                log(f"Retrying {catalog_id}: {existing['error_message'][:120]}")
                call(c, "DELETE", f"/workspaces/{stack_id}/layers/{existing['id']}")
                existing = None
            if existing and entry["topic"] == "demand" and existing["weight"] != weight:
                log(f"Setting the weight of {catalog_id} to {weight:g}")
                call(
                    c,
                    "PATCH",
                    f"/workspaces/{stack_id}/layers/{existing['id']}",
                    json={"weight": weight},
                )
            if not existing:
                log(f"Adding {catalog_id}")
                call(
                    c,
                    "POST",
                    f"/workspaces/{stack_id}/layers",
                    json={
                        "name": entry["label"],
                        "layer_type": "catalog",
                        "tags": entry["tags"],
                        "polarity": entry["polarity"],
                        "weight": weight,
                        "reach_m": entry["reach_m"],
                        "max_count": entry["max_count"],
                        "value_tag": entry["value_tag"],
                    },
                )

        # Wait until nothing is being built any more
        while True:
            layers = call(c, "GET", f"/workspaces/{stack_id}/layers")
            if all(layer["status"] in ("completed", "failed") for layer in layers):
                break
            time.sleep(5)
        by_name = {layer["name"]: layer for layer in layers}
        if all(by_name[entries[i]["label"]]["status"] == "completed" for i in LAYERS):
            break
        if attempt < 2:
            time.sleep(20)

    result = {}
    for catalog_id in LAYERS:
        layer = by_name[entries[catalog_id]["label"]]
        log(f"  {layer['status']:10} {layer['feature_count']:6}  {catalog_id}")
        result[catalog_id] = layer
    return result


def ensure_profiles(c: httpx.Client, stack_id: str, layers: dict) -> None:
    for name, profile in PROFILES.items():
        weights = {
            layers[catalog_id]["id"]: weight
            for catalog_id, weight in profile["weights"].items()
            if layers[catalog_id]["status"] == "completed"
        }
        call(
            c,
            "PUT",
            f"/workspaces/{stack_id}/profiles/{name}",
            json={"weights": weights, "description": profile["description"]},
        )


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def osm_link(lat: float, lon: float) -> str:
    return f"[Karte](https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=16/{lat}/{lon})"


def nearest_names(features) -> str:
    """Names of the nearest features; unnamed ones are counted, not dropped."""
    parts = [feature["name"] for feature in features if feature.get("name")]
    unnamed = len(features) - len(parts)
    if unnamed:
        parts.append(f"{unnamed} ohne Namen")
    # A pipe would split a Markdown table cell
    return ", ".join(parts).replace("|", "\\|") if parts else "–"


def report_layers(out, layers: dict) -> None:
    out.append("## Schichten\n")
    out.append("| Schicht | Status | Objekte | Reichweite | zählt bis |")
    out.append("|---|---|---:|---:|---:|")
    for catalog_id, layer in layers.items():
        out.append(
            f"| {layer['name']} | {layer['status']} | {layer['feature_count']} "
            f"| {layer['reach_m']:.0f} m | {layer['max_count']} |"
        )
    failed = [layer for layer in layers.values() if layer["status"] != "completed"]
    if failed:
        out.append("")
        out.append(
            "**Nicht aufgebaut:** "
            + "; ".join(f"{l['name']} ({l['error_message']})" for l in failed)
            + ". Diese Schichten fehlen in den folgenden Ergebnissen."
        )
    out.append("")


def report_potential(out, c: httpx.Client, stack_id: str) -> None:
    out.append("## 1. Potential nach Profil: Wo ist es für wen gut?\n")
    out.append(
        "Jede Schicht wirkt mit Vorzeichen und Gewicht des Profils. Die Wirkung "
        "einer Einrichtung klingt mit der Entfernung ab (Gauß) und endet an der "
        "Reichweite der Schicht; daraus ergibt sich je Schicht ein Potenzial "
        "zwischen 0 und 1. Ein Beitrag ist Gewicht × Potenzial. Der Wert ist die "
        "Summe der Beiträge geteilt durch die Summe der Gewichtsbeträge und liegt "
        "zwischen −1 und 1.\n"
    )
    for name, profile in PROFILES.items():
        data = call(
            c,
            "GET",
            f"/workspaces/{stack_id}/query/top-cells",
            params={"profile": name, "limit": 3},
        )
        out.append(f"### Profil „{name}“ ({profile['description']})\n")
        if data["cells"]:
            # A breakdown lists every layer with a weight in the profile
            weighted = sorted(
                data["cells"][0]["breakdown"],
                key=lambda b: (-abs(b["weight"]), b["name"]),
            )
            out.append(
                "Gewichte: "
                + "; ".join(f"{b['name']} {b['weight']:+g}" for b in weighted)
                + f". Summe der Beträge: {sum(abs(b['weight']) for b in weighted):g}.\n"
            )
        out.append("| Rang | Wert | Ort | stärkste Beiträge (Gewicht × Potenzial) |")
        out.append("|---:|---:|---|---|")
        for rank, cell in enumerate(data["cells"], start=1):
            top = sorted(cell["breakdown"], key=lambda b: -abs(b["contribution"]))[:3]
            parts = ", ".join(f"{b['name']} ({b['contribution']:+.1f})" for b in top)
            out.append(
                f"| {rank} | {cell['score']:.2f} | {osm_link(cell['lat'], cell['lon'])} | {parts} |"
            )
        if data["cells"]:
            best = data["cells"][0]
            around = call(
                c,
                "POST",
                f"/workspaces/{stack_id}/query/describe",
                json={"lat": best["lat"], "lon": best["lon"], "radius_m": 400},
            )
            by_id = {layer["layer_id"]: layer for layer in around["layers"]}
            ranked = sorted(
                best["breakdown"],
                key=lambda b: (-abs(b["contribution"]), -abs(b["weight"])),
            )
            out.append("")
            out.append(
                "**Rang 1 aus der Nähe:** alle Schichten mit Gewicht im Profil, "
                "nach dem Betrag ihres Beitrags; dazu, was im Umkreis von 400 m "
                "liegt. Ein negatives Gewicht stößt ab.\n"
            )
            out.append("| Schicht | Gewicht | Beitrag | Anzahl in 400 m | die nächsten, bis zu drei |")
            out.append("|---|---:|---:|---:|---|")
            for b in ranked:
                layer = by_id.get(b["layer_id"], {"count": 0, "nearest": []})
                out.append(
                    f"| {b['name']} | {b['weight']:+g} | {b['contribution']:+.1f} "
                    f"| {layer['count']} | {nearest_names(layer['nearest'])} |"
                )
        out.append("")

    data = call(
        c,
        "GET",
        f"/workspaces/{stack_id}/query/compare-profiles",
        params={"profile_a": "familie", "profile_b": "studierende", "limit": 3},
    )
    out.append("### Vergleich „familie“ gegen „studierende“\n")
    out.append(
        f"Bewertet wurden {data['cells_evaluated']} Zellen. Korrelation der beiden "
        f"Karten: {data['correlation']}. Mittlere Abweichung: "
        f"{data['mean_absolute_difference']}, größte: {data['max_absolute_difference']}.\n"
    )
    out.append("| Besser für | Ort | Wert familie | Wert studierende |")
    out.append("|---|---|---:|---:|")
    for cell in data["cells_where_a_scores_higher"]:
        out.append(
            f"| familie | {osm_link(cell['lat'], cell['lon'])} | {cell['score_a']:.2f} | {cell['score_b']:.2f} |"
        )
    for cell in data["cells_where_b_scores_higher"]:
        out.append(
            f"| studierende | {osm_link(cell['lat'], cell['lon'])} | {cell['score_a']:.2f} | {cell['score_b']:.2f} |"
        )
    out.append("")


def report_supply_demand(out, c: httpx.Client, stack_id: str, layers: dict) -> None:
    out.append("## 2. Angebot und Nachfrage (2SFCA): Wo fehlen Apotheken?\n")
    data = call(
        c,
        "POST",
        f"/workspaces/{stack_id}/query/supply-demand",
        json={
            "supply_layer_id": layers["pharmacies"]["id"],
            "demand_layer_id": layers["residential_buildings"]["id"],
            "catchment_m": 1000,
            "decay": "gaussian",
            "limit": 5,
        },
    )
    summary = data["summary"]
    out.append(
        f"Angebot: Apotheken im Gebiet und im mindestens {MARGIN_KM} km breiten "
        "Rand darum, jede mit Kapazität 1. Nachfrage: Wohngeschosse im Gebiet als "
        "Näherung für Bevölkerung. Einzugsbereich 1.000 m, Gauß-Abklingen.\n"
    )
    out.append(
        f"- {summary['facilities']} Apotheken für {summary['total_demand']:.0f} "
        f"Wohngeschosse in {summary['demand_cells']} Zellen\n"
        f"- Im Mittel {summary['mean_accessibility'] * 1000:.2f} Apotheken je 1.000 Wohngeschosse\n"
        f"- {summary['share_of_demand_without_access'] * 100:.1f} % der Nachfrage "
        "haben keine Apotheke im Einzugsbereich\n"
    )
    out.append("**Am schlechtesten versorgte Zellen**\n")
    out.append("| Ort | Wohngeschosse | Apotheken je 1.000 |")
    out.append("|---|---:|---:|")
    for cell in data["underserved_cells"]:
        out.append(
            f"| {osm_link(cell['lat'], cell['lon'])} | {cell['demand']:.0f} | {cell['accessibility'] * 1000:.2f} |"
        )
    out.append("")
    out.append("**Apotheken mit der größten nach Entfernung gewichteten Nachfrage**\n")
    out.append("| Apotheke | Wohngeschosse, nach Entfernung gewichtet |")
    out.append("|---|---:|")
    for site in data["facilities_under_most_pressure"]:
        out.append(f"| {site['name'] or 'ohne Namen'} | {site['demand_in_catchment']:.0f} |")
    out.append("")
    # demand_in_catchment is weighted by the decay, as in step 1 of the 2SFCA
    out.append(
        "Gewichtet wie in der Berechnung: Wohngeschosse an der Apotheke zählen voll, "
        "in 500 m Entfernung etwa ein Drittel, in 1.000 m kaum noch. Die Zahlen sind "
        "deshalb kleiner als die Wohngeschosse im Umkreis von 1.000 m.\n"
    )


def report_huff(out, c: httpx.Client, stack_id: str, layers: dict) -> None:
    out.append("## 3. Wettbewerb (Huff): Was würde ein neuer Supermarkt gewinnen?\n")
    stores = layers["supermarkets"]["id"]
    demand = layers["residential_buildings"]["id"]

    # Candidate site: the cell with the most demand among the worst supplied
    gaps = call(
        c,
        "POST",
        f"/workspaces/{stack_id}/query/supply-demand",
        json={
            "supply_layer_id": stores,
            "demand_layer_id": demand,
            "catchment_m": 1000,
            "decay": "gaussian",
            "limit": 50,
        },
    )
    candidate_cell = max(
        gaps["underserved_cells"][:CANDIDATE_POOL], key=lambda cell: cell["demand"]
    )
    candidate = {
        "lat": candidate_cell["lat"],
        "lon": candidate_cell["lon"],
        "attractiveness": 1,
        "label": "Neuer Standort",
    }

    data = call(
        c,
        "POST",
        f"/workspaces/{stack_id}/query/huff",
        json={
            "store_layer_id": stores,
            "demand_layer_id": demand,
            "alpha": 1,
            "beta": 2,
            "max_distance_m": 3000,
            "candidate": candidate,
            "limit": 5,
        },
    )
    summary = data["summary"]
    out.append(
        "Alle Supermärkte gelten als gleich attraktiv (Attraktivität 1), weil "
        "OpenStreetMap keine Verkaufsflächen liefert. Entfernungsexponent 2, "
        "betrachtet werden Märkte bis 3.000 m. Die Exponenten sind Annahmen. "
        f"Supermärkte zählen im Gebiet und im mindestens {MARGIN_KM} km breiten "
        "Rand, Nachfrage nur im Gebiet.\n"
    )
    out.append(
        f"{summary['stores']} Supermärkte, {summary['total_demand']:.0f} Wohngeschosse. "
        f"Ohne Markt in Reichweite: {summary['demand_without_store_in_reach']:.0f}.\n"
    )
    out.append("**Größte erwartete Marktanteile heute**\n")
    out.append("| Markt | Anteil | erwartete Nachfrage |")
    out.append("|---|---:|---:|")
    for store in data["stores"]:
        out.append(
            f"| {store['name'] or 'ohne Namen'} | {store['market_share'] * 100:.1f} % | {store['expected_demand']:.0f} |"
        )
    out.append("")

    result = data["candidate"]
    empty = (
        "; dort liegt kein Supermarkt im Einzugsbereich"
        if candidate_cell["accessibility"] == 0
        else ""
    )
    out.append(
        f"**Neuer Standort** ({osm_link(result['lat'], result['lon'])}), gewählt als "
        f"die nachfragestärkste unter den {CANDIDATE_POOL} Zellen, die am "
        "schlechtesten mit Supermärkten versorgt sind (2SFCA, Einzugsbereich "
        f"1.000 m, Gauß-Abklingen{empty}):\n"
    )
    km = km_from_center(result["lat"], result["lon"])
    edge = (
        f", weniger als {MARGIN_KM} km vom Rand des Gebiets: Nachfrage jenseits "
        "des Rands zählt nicht mit, die erwartete Nachfrage ist deshalb zu "
        "niedrig, Anteil und Rang sind unsicher"
        if km > STACK["radius_km"] - MARGIN_KM
        else ""
    )
    out.append(
        f"- erwarteter Marktanteil {result['market_share'] * 100:.1f} %, "
        f"Rang {result['rank_among_stores']} von {summary['stores'] + 1}\n"
        f"- erwartete Nachfrage {result['expected_demand']:.0f} Wohngeschosse, davon "
        f"{result['newly_served_demand']:.0f} bisher ohne Markt in Reichweite\n"
        f"- {km:.1f} km vom Zentrum{edge}\n"
    )
    if result["takes_most_from"]:
        out.append("| Verliert am meisten | Nachfrage vorher | Verlust |")
        out.append("|---|---:|---:|")
        for store in result["takes_most_from"]:
            out.append(
                f"| {store['name'] or 'ohne Namen'} | {store['demand_before']:.0f} | "
                f"{store['demand_lost']:.0f} ({store['share_lost'] * 100:.0f} %) |"
            )
    out.append("")


def main() -> None:
    c = client()
    stack = ensure_stack(c)
    layers = ensure_layers(c, stack["id"])
    ensure_profiles(c, stack["id"], layers)

    out = []
    out.append("# GeoQB-Demo: Standortmodelle für Erfurt\n")
    fetched = fetch_times(layers)
    out.append(
        f"Erzeugt am {datetime.now(timezone.utc):%d.%m.%Y %H:%M} UTC mit "
        "`demo/analysis/run_demo.py`. Alle Zahlen stammen aus diesem Lauf."
        + (
            f" Die OpenStreetMap-Daten der Schichten wurden {fetched} abgerufen."
            if fetched
            else ""
        )
        + "\n"
    )
    out.append(
        f"Gebiet: {STACK['radius_km']} km um das Zentrum von Erfurt, H3-Auflösung "
        f"{STACK['resolution']}. Stapel-ID: `{stack['id']}`.\n"
    )
    report_layers(out, layers)

    ready = {key for key, layer in layers.items() if layer["status"] == "completed"}
    report_potential(out, c, stack["id"])
    if {"pharmacies", "residential_buildings"} <= ready:
        report_supply_demand(out, c, stack["id"], layers)
    else:
        out.append("## 2. Angebot und Nachfrage\n\nEntfällt: eine benötigte Schicht fehlt.\n")
    if {"supermarkets", "residential_buildings"} <= ready:
        report_huff(out, c, stack["id"], layers)
    else:
        out.append("## 3. Wettbewerb\n\nEntfällt: eine benötigte Schicht fehlt.\n")

    out.append("## Einordnung\n")
    out.append(
        "- Datenquelle: OpenStreetMap über die Overpass API, Open Database License "
        "(ODbL), © OpenStreetMap-Mitwirkende. Die Daten sind stellenweise lückenhaft.\n"
        "- Nachfrage ist eine Näherung: Wohngebäude, gewichtet mit ihrer Geschosszahl, "
        "wo OpenStreetMap sie kennt, sonst mit 1. Das sind keine Einwohnerzahlen.\n"
        "- Entfernungen sind Luftlinien, keine Wege.\n"
        f"- Rand des Gebiets: Angebot zählt mindestens {MARGIN_KM} km über das "
        "Gebiet hinaus (in den Ecken mehr), Nachfrage nur innerhalb der "
        f"{STACK['radius_km']} km um das Zentrum. Einrichtungen und Standorte "
        "am Rand bekommen deshalb zu wenig "
        "Nachfrage zugerechnet, und Zellen am Rand wirken besser versorgt, als "
        "sie sind.\n"
        "- Die Profilgewichte und die Huff-Exponenten sind Annahmen und nicht an "
        "beobachtetem Verhalten kalibriert.\n"
    )
    print("\n".join(out))


if __name__ == "__main__":
    main()
