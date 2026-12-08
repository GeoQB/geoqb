"""
One scripted GeoQB demo per target group, all for the same city.

Each demo plays an agent that answers one business question over the GeoQB MCP
server: it composes a stack, has it built from OpenStreetMap and queries it.
The first target group (Lernort analysis) has its own script,
lernort_walkthrough.py; this file holds the other nine.

Usage (after demo/start.sh):
    geoqb-mcp/.venv/bin/python demo/mcp/zielgruppen.py list
    geoqb-mcp/.venv/bin/python demo/mcp/zielgruppen.py 07-einzelhandel
    geoqb-mcp/.venv/bin/python demo/mcp/zielgruppen.py all --save --cleanup

--save writes each transcript to demo/mcp/runs/<name>.md instead of stdout.
--cleanup deletes the stack at the end of each demo.
"""
import argparse
import asyncio
import sys
from pathlib import Path
from typing import Dict, List

from geoqb_demo import (
    RADIUS_KM,
    Demo,
    agent,
    contributions,
    distinct_areas,
    km_from_center,
    note,
    out,
    run,
    set_output,
    step,
    table,
)

RUNS = Path(__file__).resolve().parent / "runs"

# -- layers used by several demos ---------------------------------------------

# Stops also serve to name places: "near stop X" is easier to follow than
# coordinates. With weight 0 they do not enter a score.
STOPS_FOR_NAMES = dict(
    key="oepnv",
    name="ÖPNV-Haltestellen",
    catalog="public_transport",
    weight=0,
    why="nur um Orte zu benennen, zählt nicht im Score",
)

# OpenStreetMap has no residents. The catalog's residential buildings, weighted
# by their number of levels where that is tagged (the entry's value_tag), are a
# rough stand-in for demand.
HOUSING = dict(
    key="wohnen",
    name="Wohngebäude",
    catalog="residential_buildings",
    weight=0,
    why="Näherung für Nachfrage: Wohngebäude, gewichtet mit der Geschosszahl",
)
HOUSING_LIMIT = (
    "Die Nachfrage ist eine Näherung: als Wohngebäude getaggte Gebäude in "
    "OpenStreetMap, gewichtet mit der Geschosszahl, wo sie eingetragen ist "
    "(sonst 1). Das sind keine Einwohner, Haushalte oder Kunden. Für eine "
    "belastbare Aussage lädt man eigene Zahlen hoch: wenige hundert Punkte über "
    "`geoqb_upload_layer`, größere Daten wie ein Zensus-Gitter über die API."
)
# The API loads layers at least 2 km beyond the area, but supply-demand and market
# shares count demand only inside it (see docs/METHODS.md, "Edge of the data").
EDGE_LIMIT = (
    "Rand des Gebiets: Angebot wird mindestens 2 km über das Gebiet hinaus "
    f"geladen (in den Ecken mehr), Nachfrage zählt nur innerhalb der {RADIUS_KM} "
    "km um das Zentrum. "
    "Einrichtungen und Kandidaten am Rand bekommen deshalb zu wenig Nachfrage "
    "zugerechnet, und Zellen am Rand wirken besser versorgt, als sie sind."
)

PARKS = dict(key="parks", name="Parks und Naturschutzgebiete", catalog="parks", why="Erholung")

ON_STOP_NOTE = (
    "Weil die Orte auf Haltestellen liegen, ist das ÖPNV-Potenzial überall "
    "nahe 1 und unterscheidet sie nicht."
)

# Candidate points are named after a public transport stop next to them and
# carry the coordinates of that stop in OpenStreetMap. The one exception is the
# Zughafen Kulturbahnhof, a venue with its own coordinates; the nearest stop,
# Rudolstädter Straße, is about 300 m away.
STOP = {
    "Brühler Garten": (50.9730, 11.0214),
    "Rieth": (51.0050, 11.0161),
    "Wiesenhügel": (50.9503, 11.0627),
    "Messe": (50.9610, 10.9894),
    "egapark": (50.9650, 10.9979),
    "Stadtmuseum/Kaisersaal": (50.9796, 11.0345),
    "Zughafen Kulturbahnhof": (50.9745, 11.0479),
    "Thüringenhalle": (50.9586, 11.0352),
    "Erfurt Hbf": (50.9723, 11.0381),
    "Bundesarbeitsgericht": (50.9764, 11.0103),
    "Hanseplatz / FH": (50.9844, 11.0455),
    "Europaplatz": (51.0129, 10.9919),
    "Anger": (50.9764, 11.0343),
}


def at(stop: str, label: str = "") -> dict:
    lat, lon = STOP[stop]
    return {"label": label or stop, "lat": lat, "lon": lon}


async def score(demo: Demo, locations: List[dict], shown: str = "", **extra) -> dict:
    arguments = {"stack_id": demo.stack_id, "locations": locations, **extra}
    return await demo.call("geoqb_score_locations", arguments, shown=shown)


def potential_matrix(demo: Demo, data: dict, keys: List[str]) -> None:
    """Candidates as rows, the potential of each layer as columns."""
    keys = [k for k in keys if k in demo.layers]
    rows = []
    for location in data["locations"]:
        by_layer = {b["layer_id"]: b for b in location["breakdown"]}
        rows.append(
            [location["label"], location["score"]]
            + [by_layer.get(demo.id(k), {}).get("potential", "–") for k in keys]
        )
    table(["Ort", "Score"] + [demo.layers[k]["name"] for k in keys], rows)


async def set_profiles(demo: Demo, profiles: Dict[str, dict]) -> None:
    for name, profile in profiles.items():
        out(f"Profil `{name}`: {profile['description']} Gewichte: {demo.readable(profile['weights'])}")
        out()
        await demo.call(
            "geoqb_set_profile",
            {
                "stack_id": demo.stack_id,
                "name": name,
                "weights": demo.weights(profile["weights"]),
                "description": profile["description"],
            },
            shown=f"`{name}`",
        )


async def profile_matrix(demo: Demo, locations: List[dict], profiles: List[str]) -> Dict[str, Dict[str, float]]:
    """Score the same locations with every profile. Returns label -> profile -> score."""
    scores: Dict[str, Dict[str, float]] = {loc["label"]: {} for loc in locations}
    for profile in profiles:
        data = await score(demo, locations, shown=f"dieselben Orte, `\"profile\": \"{profile}\"`", profile=profile)
        for location in data["locations"]:
            scores[location["label"]][profile] = location["score"]
    table(
        ["Ort"] + [f"Score {p}" for p in profiles],
        [[label] + [scores[label][p] for p in profiles] for label in scores],
    )
    for profile in profiles:
        winner = max(scores, key=lambda label: scores[label][profile])
        out(f"- `{profile}`: am besten {winner} ({scores[winner][profile]})")
    out()
    return scores


async def compose(demo: Demo, name: str, description: str, why: str, specs: List[dict]) -> None:
    """Steps 1 to 3 of every demo: catalog, stack and layers, build, check."""
    step(1, "Katalog ansehen, Stapel zusammenstellen")
    agent("Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.")
    await demo.load_catalog()
    await demo.create_stack(name, description)
    agent(why)
    await demo.add_layers(specs)

    step(2, "Aufbau aus OpenStreetMap")
    await demo.build()

    step(3, "Sind die Schichten plausibel gefüllt?")
    demo.layer_stats = await demo.stats()


# -- 02 sales prospecting ------------------------------------------------------


async def vertrieb(demo: Demo) -> None:
    await compose(
        demo,
        "Vertriebsgebiet Praxen Erfurt",
        "Wo häufen sich Arztpraxen, Zahnärzte und Apotheken für Vertriebsbesuche?",
        "Der Vertrieb will Praxen, Zahnärzte und Apotheken getrennt zählen. Der "
        "Katalog hat Ärzte (`doctors`) und Apotheken (`pharmacies`), aber keine "
        "Zahnärzte; die definiere ich selbst. Damit alle drei nach denselben "
        "Regeln zählen, setze ich für alle 800 m Reichweite und max_count 3; "
        "Apotheken gewichte ich halb.",
        [
            dict(key="praxen", name="Arztpraxen", catalog="doctors", reach_m=800, max_count=3, weight=1, why="Hauptzielgruppe"),
            dict(key="zahn", name="Zahnarztpraxen", tags={"amenity": "dentist"}, reach_m=800, max_count=3, weight=1, why="zweite Zielgruppe"),
            dict(key="apo", name="Apotheken", catalog="pharmacies", reach_m=800, max_count=3, weight=0.5, why="liegen oft neben Praxen, kleineres Potenzial"),
            STOPS_FOR_NAMES,
        ],
    )
    demo.require("praxen")
    agent(
        "Die Objektzahlen sind die Marktgröße, soweit OpenStreetMap sie kennt. "
        "Praxen sind dort erfahrungsgemäß unvollständig erfasst; die Zahl ist "
        "eine Untergrenze."
    )

    step(4, "Wo lohnt sich ein Besuchstag?")
    agent(
        "Ich suche die Zellen mit der höchsten Dichte und fasse Nachbarzellen "
        "zu Gebieten zusammen (mindestens 1500 m Abstand)."
    )
    data = await demo.call("geoqb_top_cells", {"stack_id": demo.stack_id, "limit": 50})
    areas = distinct_areas(data["cells"], 4, 1500)
    out(f"{data['cells_evaluated']} Zellen bewertet, {len(areas)} getrennte Gebiete unter den besten 50.")
    out()

    step(5, "Wen trifft man dort an?")
    agent("Je Gebiet: wie viele Adressen liegen in 500 m, und welche sind die nächsten?")
    rows = []
    for i, area in enumerate(areas):
        place = await demo.near(area["lat"], area["lon"])
        out(f"### Gebiet {chr(65 + i)}: {place}, Score {area['score']}")
        out()
        layers = await demo.describe(area["lat"], area["lon"], 500)
        shown = [l for l in layers if l["layer_id"] != demo.id("oepnv")]
        table(["Schicht", "Anzahl in 500 m", "die drei nächsten"], [[l["name"], l["count"], demo.nearest_text(l)] for l in shown])
        rows.append([chr(65 + i), place, area["score"]] + [l["count"] for l in shown])
    step(6, "Ergebnis: Besuchsgebiete im Vergleich")
    table(["Gebiet", "Lage", "Score"] + [l["name"] + " in 500 m" for l in shown], rows)

    demo.limits(
        7,
        [
            "GeoQB kennt Adressen, keine Ansprechpartner, keine Praxisgröße und "
            "keine vorhandene Software. Die Liste sagt, wohin man fährt, nicht, "
            "wer kauft.",
            "Je Abfrage nennt GeoQB pro Schicht nur die drei nächsten Einrichtungen "
            "mit Namen. Eine vollständige Besuchsliste braucht mehrere Abfragen.",
        ],
    )


# -- 03 listing enrichment -----------------------------------------------------

LISTINGS = [
    at("Brühler Garten", "Inserat A (Brühlervorstadt, Hst. Brühler Garten)"),
    at("Rieth", "Inserat B (Erfurt-Nord, Hst. Rieth)"),
    at("Wiesenhügel", "Inserat C (Südost, Hst. Wiesenhügel)"),
]
LISTING_NOTE = (
    "Die drei Inserate sind angenommen. Ihre Koordinaten sind die einer "
    "Haltestelle im jeweiligen Stadtteil. " + ON_STOP_NOTE
)

EVERYDAY = [
    dict(key="lebensmittel", name="Lebensmittel", catalog="groceries", why="täglicher Bedarf"),
    dict(key="oepnv", name="ÖPNV-Haltestellen", catalog="public_transport", why="Anbindung"),
    dict(key="schulen", name="Schulen", catalog="schools", why="für Familien"),
    dict(key="kitas", name="Kitas", catalog="childcare", why="für Familien"),
    PARKS,
    dict(key="gesundheit", name="Ärzte und Apotheken", catalog="healthcare", why="Versorgung"),
    dict(key="spiel", name="Spiel- und Sportplätze", catalog="playgrounds_and_sports", why="Freizeit"),
    dict(key="strassen", name="Autobahnen und Schnellstraßen", catalog="major_roads", polarity="negative", why="Lärm, zählt negativ"),
]


async def inserate(demo: Demo) -> None:
    await compose(
        demo,
        "Lagebeschreibung Inserate Erfurt",
        "Umgebungstexte und Lage-Score für Wohnungsinserate.",
        "Für eine Lagebeschreibung reichen Schichten aus dem Katalog.",
        EVERYDAY,
    )

    step(4, "Lage-Score je Inserat")
    note(LISTING_NOTE)
    data = await score(demo, LISTINGS)
    potential_matrix(demo, data, [s["key"] for s in EVERYDAY])
    note(
        "Die Spalten zeigen das Potenzial je Schicht (0 bis 1). Die "
        "Straßen-Schicht zählt negativ: Ein hoher Wert dort senkt den Score."
    )

    step(5, "Umgebungstext je Inserat")
    agent(
        "Für den Text frage ich je Inserat ab, was in 800 m liegt, und setze die "
        "Antwort in Sätze um. Ich schreibe nur, was in der Antwort steht."
    )
    for listing in LISTINGS:
        out(f"### {listing['label']}")
        out()
        layers = await demo.describe(listing["lat"], listing["lon"], 800)
        sentences = []
        for layer in layers:
            negative = layer["polarity"] == "negative"
            if layer["count"] == 0:
                if negative:
                    sentences.append(f"Keine {layer['name']} im Umkreis von 800 m.")
                continue
            first = layer["nearest"][0]
            named = f" ({first['name']})" if first["name"] else ""
            if negative:
                sentences.append(f"{layer['name']}: nächster Abschnitt in {first['distance_m']} m.")
            else:
                sentences.append(f"{layer['name']}: {layer['count']} Einträge im Umkreis, der nächste{named} in {first['distance_m']} m.")
        out("> " + " ".join(sentences))
        out()

    demo.limits(
        6,
        [
            LISTING_NOTE,
            "Der Text nennt, was in der Nähe liegt, nicht dessen Qualität: keine "
            "Aussage über freie Kita-Plätze, Taktung der Linien oder den Ruf "
            "einer Schule.",
            "Die Zahlen zählen Einträge in OpenStreetMap, nicht Einrichtungen, wie "
            "man sie im Alltag zählt: Eine Haltestelle besteht aus mehreren "
            "Einträgen (je Bahnsteig und Halteposition).",
        ],
    )


# -- 04 same flat, different buyers ---------------------------------------------

BUYER_PROFILES = {
    "familie": {
        "description": "Familie mit kleinen Kindern.",
        "weights": {"kitas": 3, "schulen": 2, "spiel": 2, "parks": 2, "lebensmittel": 1, "oepnv": 1, "strassen": -2, "bars": -1},
    },
    "studierende": {
        "description": "Studierende.",
        "weights": {"hochschulen": 3, "bars": 2, "cafes": 2, "oepnv": 2, "lebensmittel": 1},
    },
    "senioren": {
        "description": "Ältere Menschen, die kurze Wege brauchen.",
        "weights": {"gesundheit": 3, "lebensmittel": 2, "oepnv": 2, "parks": 1, "strassen": -1, "bars": -1},
    },
}


async def kaeuferprofile(demo: Demo) -> None:
    await compose(
        demo,
        "Käuferprofile Erfurt",
        "Dieselbe Wohnung aus Sicht verschiedener Zielgruppen.",
        "Zu den Alltags-Schichten nehme ich Cafés, Hochschulen sowie Bars und "
        "Kneipen aus dem Katalog. Bars ziehen die einen an und stören die "
        "anderen; das legen die Profile fest.",
        EVERYDAY
        + [
            dict(key="cafes", name="Cafés", catalog="cafes", why="Treffpunkte"),
            dict(key="hochschulen", name="Hochschulen", catalog="higher_education", why="für Studierende"),
            dict(key="bars", name="Bars und Kneipen", catalog="nightlife", why="Ausgehen oder Lärm, je nach Profil"),
        ],
    )

    step(4, "Drei Profile anlegen")
    agent(
        "Ein Profil ist ein benannter Satz Gewichte. Dieselbe Schicht kann ein "
        "Profil anziehen und ein anderes abstoßen; was ein Profil nicht nennt, "
        "zählt für es nicht."
    )
    await set_profiles(demo, BUYER_PROFILES)

    step(5, "Dieselben drei Inserate, drei Blickwinkel")
    note(LISTING_NOTE)
    await profile_matrix(demo, LISTINGS, list(BUYER_PROFILES))

    step(6, "Wo sind sich Familie und Studierende uneinig?")
    data = await demo.call(
        "geoqb_compare_profiles",
        {"stack_id": demo.stack_id, "profile_a": "familie", "profile_b": "studierende", "limit": 2},
    )
    out(
        f"{data['cells_evaluated']} Zellen verglichen. Korrelation der beiden Karten: "
        f"{data['correlation']}, mittlere Abweichung {data['mean_absolute_difference']}."
    )
    out()
    rows = []
    for favored, key in (("familie", "cells_where_a_scores_higher"), ("studierende", "cells_where_b_scores_higher")):
        for cell in data[key]:
            rows.append([favored, await demo.near(cell["lat"], cell["lon"]), cell["score_a"], cell["score_b"]])
    table(["klar bevorzugt von", "Lage", "Score familie", "Score studierende"], rows)

    step(7, "Die beste Lage je Profil")
    rows = []
    for name in BUYER_PROFILES:
        data = await demo.call("geoqb_top_cells", {"stack_id": demo.stack_id, "limit": 1, "profile": name})
        cell = data["cells"][0]
        rows.append([name, await demo.near(cell["lat"], cell["lon"]), cell["score"], contributions(cell["breakdown"])])
    table(["Profil", "beste Zelle", "Score", "stärkste Beiträge (Potenzial, − = stößt ab)"], rows)

    demo.limits(
        8,
        [
            LISTING_NOTE,
            "Die Profile sind Annahmen darüber, was Gruppen wichtig ist. Ob sie "
            "stimmen, zeigt erst der Abgleich mit echtem Verhalten, etwa Anfragen "
            "je Inserat.",
        ],
    )


# -- 05 event and offsite planning ----------------------------------------------

VENUES = [at("Messe"), at("egapark"), at("Stadtmuseum/Kaisersaal"), at("Zughafen Kulturbahnhof"), at("Thüringenhalle")]
VENUE_NOTE = (
    "Vier Orte sind nach der Haltestelle benannt, deren Koordinaten sie tragen; "
    "bei ihnen ist das ÖPNV-Potenzial nahe 1 und unterscheidet sie nicht. Der "
    "Zughafen Kulturbahnhof trägt seine eigenen Koordinaten und liegt nicht an "
    "einer Haltestelle."
)


async def veranstaltung(demo: Demo) -> None:
    specs = [
        dict(key="hotels", name="Unterkünfte", catalog="accommodation", weight=1, why="Gäste übernachten in Laufweite"),
        dict(key="restaurants", name="Restaurants", tags={"amenity": "restaurant"}, reach_m=500, max_count=3, weight=1, why="Abendessen ohne Transfer"),
        dict(key="cafes", name="Cafés", catalog="cafes", weight=0.5, why="Pausen"),
        dict(key="oepnv", name="ÖPNV-Haltestellen", catalog="public_transport", weight=1, why="Anreise in der Stadt"),
        dict(key="bahnhof", name="Bahnhöfe", tags={"railway": "station"}, reach_m=3000, max_count=1, weight=1, why="Anreise von außerhalb; einer reicht, darf weiter weg sein"),
        {**PARKS, "weight": 0.5, "why": "Pausen im Freien"},
    ]
    await compose(
        demo,
        "Tagungsorte Erfurt",
        "Welcher Veranstaltungsort hat Unterkunft, Essen und Anreise in Laufweite?",
        "Restaurants und Bahnhöfe stehen nicht im Katalog, ich definiere sie "
        "selbst. Für Bahnhöfe setze ich eine große Reichweite und max_count 1: "
        "Einer genügt.",
        specs,
    )

    step(4, "Fünf Orte im Vergleich")
    note(VENUE_NOTE)
    data = await score(demo, VENUES)
    keys = [s["key"] for s in specs]
    potential_matrix(demo, data, keys)
    best, last = data["locations"][0], data["locations"][-1]

    step(5, "Warum liegt der beste vorn und der letzte hinten?")
    for location in (best, last):
        out(f"### {location['label']} (Score {location['score']})")
        out()
        layers = await demo.describe(location["lat"], location["lon"], 500)
        table(["Schicht", "Anzahl in 500 m", "die drei nächsten"], [[l["name"], l["count"], demo.nearest_text(l)] for l in layers if l["layer_id"] != demo.id("oepnv")])

    step(6, "Was, wenn die Gruppe mit dem Reisebus kommt?")
    agent(
        "Dann zählen Bahnhof und ÖPNV nicht. Ich setze beide Gewichte für diese "
        "eine Abfrage auf 0, ohne den Stapel zu ändern."
    )
    override = demo.weights({"bahnhof": 0, "oepnv": 0})
    rerun = await score(demo, VENUES, shown="dieselben Orte, `weights`: Bahnhöfe 0, ÖPNV 0", weights=override)
    before = {l["label"]: l["score"] for l in data["locations"]}
    table(["Ort", "Score mit Bahn", "Score mit Reisebus"], [[l["label"], before[l["label"]], l["score"]] for l in rerun["locations"]])

    demo.limits(
        7,
        [
            VENUE_NOTE,
            "GeoQB weiß nicht, ob ein Ort Räume in der nötigen Größe hat, ob er "
            "frei ist und was er kostet. Dasselbe gilt für die Unterkünfte.",
        ],
    )


# -- 06 office location ---------------------------------------------------------

OFFICES = [
    at("Erfurt Hbf", "Bahnhofsviertel (Hst. Erfurt Hbf)"),
    at("Bundesarbeitsgericht", "Brühl (Hst. Bundesarbeitsgericht)"),
    at("Hanseplatz / FH", "Hanseviertel (Hst. Hanseplatz / FH)"),
    at("Europaplatz", "Erfurt-Nord (Hst. Europaplatz)"),
]
STAFF_PROFILES = {
    "pendler": {"description": "Mitarbeitende, die mit der Bahn pendeln.", "weights": {"bahnhof": 3, "oepnv": 2, "restaurants": 1, "cafes": 1}},
    "eltern": {"description": "Mitarbeitende mit kleinen Kindern.", "weights": {"kitas": 3, "lebensmittel": 2, "oepnv": 1, "parks": 1}},
    "ausgleich": {"description": "Mitarbeitende, denen Mittagspause und Sport wichtig sind.", "weights": {"fitness": 2, "parks": 2, "restaurants": 2, "cafes": 1}},
}


async def buero(demo: Demo) -> None:
    specs = [
        dict(key="oepnv", name="ÖPNV-Haltestellen", catalog="public_transport", why="täglicher Arbeitsweg"),
        dict(key="bahnhof", name="Bahnhöfe", tags={"railway": "station"}, reach_m=3000, max_count=1, why="Pendler und Geschäftsreisen"),
        dict(key="restaurants", name="Restaurants", tags={"amenity": "restaurant"}, reach_m=500, max_count=3, why="Mittagspause"),
        dict(key="cafes", name="Cafés", catalog="cafes", weight=0.5, why="Besprechungen außer Haus"),
        dict(key="kitas", name="Kitas", catalog="childcare", why="Eltern im Team"),
        dict(key="lebensmittel", name="Lebensmittel", catalog="groceries", weight=0.5, why="Einkauf auf dem Heimweg"),
        dict(key="fitness", name="Fitnessstudios", tags={"leisure": "fitness_centre"}, reach_m=1000, max_count=2, weight=0.5, why="Ausgleich"),
        {**PARKS, "weight": 0.5, "why": "Mittagspause im Freien"},
    ]
    await compose(
        demo,
        "Bürostandort Erfurt",
        "Welche von vier Adressen passt zu unserem Team?",
        "Drei Schichten definiere ich selbst (Bahnhöfe, Restaurants, "
        "Fitnessstudios), der Rest kommt aus dem Katalog.",
        specs,
    )

    step(4, "Vier Adressen mit den Standardgewichten")
    note("Die Adressen sind angenommen; ihre Koordinaten sind die der genannten Haltestelle. " + ON_STOP_NOTE)
    data = await score(demo, OFFICES)
    potential_matrix(demo, data, [s["key"] for s in specs])
    best_candidate = data["locations"][0]

    step(5, "Dieselben Adressen aus Sicht von drei Gruppen im Team")
    await set_profiles(demo, STAFF_PROFILES)
    await profile_matrix(demo, OFFICES, list(STAFF_PROFILES))

    step(6, "Ist die Vorauswahl überhaupt gut?")
    agent(
        "Ich prüfe, ob es in der Stadt Lagen gibt, die besser abschneiden als "
        "die beste der vier Adressen."
    )
    top = await demo.call("geoqb_top_cells", {"stack_id": demo.stack_id, "limit": 1})
    cell = top["cells"][0]
    place = await demo.near(cell["lat"], cell["lon"])
    table(
        ["", "Lage", "Score"],
        [
            ["beste der vier Adressen", best_candidate["label"], best_candidate["score"]],
            [f"beste von {top['cells_evaluated']} Zellen", place, cell["score"]],
        ],
    )

    demo.limits(
        7,
        [
            "GeoQB kennt keine Mieten, keine freien Flächen und nicht, wo die "
            "Mitarbeitenden wohnen. Wohnorte ließen sich als eigene Schicht "
            "hochladen (`geoqb_upload_layer`).",
        ],
    )


# -- 07 retail site selection (Huff) ---------------------------------------------


async def huff(demo: Demo, candidate=None, shown: str = "", **extra) -> dict:
    arguments = {
        "stack_id": demo.stack_id,
        "store_layer_id": demo.id("angebot"),
        "demand_layer_id": demo.id("wohnen"),
        **extra,
    }
    if candidate:
        arguments["candidate"] = candidate
    return await demo.call("geoqb_market_shares", arguments, shown=shown)


async def gaps(demo: Demo, catchment_m: float, decay: str, limit: int, shown: str = "") -> dict:
    return await demo.call(
        "geoqb_supply_demand",
        {
            "stack_id": demo.stack_id,
            "supply_layer_id": demo.id("angebot"),
            "demand_layer_id": demo.id("wohnen"),
            "catchment_m": catchment_m,
            "decay": decay,
            "limit": limit,
        },
        shown=shown or f"`{{\"catchment_m\": {catchment_m}, \"decay\": \"{decay}\", \"limit\": {limit}}}`",
    )


def summary_table(summary: dict, labels: Dict[str, str]) -> None:
    rows = []
    for key, label in labels.items():
        value = summary.get(key)
        if key.startswith("share_") and value is not None:
            value = f"{value * 100:.1f} %"
        rows.append([label, value])
    table(["Kennzahl", "Wert"], rows)


async def einzelhandel(demo: Demo) -> None:
    await compose(
        demo,
        "Standortwahl Supermarkt Erfurt",
        "Welchen Anteil der Nachfrage würde ein neuer Markt gewinnen, und wem nähme er ihn?",
        "Ich brauche zwei Schichten: die Wettbewerber und die Nachfrage. Beide "
        "hat der Katalog. Einwohner hat OpenStreetMap nicht; als Näherung nehme "
        "ich Wohngebäude, gewichtet mit der Geschosszahl.",
        [
            dict(key="angebot", name="Supermärkte", catalog="supermarkets", weight=1, why="Wettbewerber"),
            HOUSING,
            STOPS_FOR_NAMES,
        ],
    )
    demo.require("angebot", "wohnen")

    step(4, "Ausgangslage: Wer hat heute welchen Anteil?")
    agent(
        "Huff-Modell mit den üblichen Annahmen alpha 1, beta 2. Alle Märkte "
        "gelten als gleich attraktiv, weil OpenStreetMap keine Verkaufsflächen "
        "liefert."
    )
    base = await huff(demo, limit=5, shown="`{\"alpha\": 1, \"beta\": 2, \"limit\": 5}`")
    summary_table(base["summary"], {"stores": "Märkte", "demand_cells": "Zellen mit Nachfrage", "total_demand": "Nachfrage gesamt (Gebäude × Geschosse)", "demand_without_store_in_reach": "Nachfrage ohne Markt in 5 km"})
    table(["Markt", "erwartete Nachfrage", "Marktanteil"], [[f"[{s['name'] or 'ohne Namen'}]({s['osm_url']})", s["expected_demand"], f"{s['market_share'] * 100:.1f} %"] for s in base["stores"]])

    step(5, "Wo ist die Nahversorgung dünn?")
    agent("Ich suche Wohnlagen ohne Supermarkt in 1000 m; die größten zuerst.")
    data = await gaps(demo, 1000, "step", 30)
    share = data["summary"]["share_of_demand_without_access"]
    out(f"Anteil der Nachfrage ohne Supermarkt in 1000 m Luftlinie: {share * 100:.1f} %.")
    out()
    empty = [c for c in data["underserved_cells"] if c["accessibility"] == 0]
    candidates = []
    for cell in distinct_areas(empty or data["underserved_cells"], 2, 1000):
        place = await demo.near(cell["lat"], cell["lon"])
        candidates.append({"label": f"Lücke {place}", "lat": cell["lat"], "lon": cell["lon"], "attractiveness": 1})
    lat, lon = at("Anger")["lat"], at("Anger")["lon"]
    candidates.append({"label": "Innenstadt (Hst. Anger), zum Vergleich", "lat": lat, "lon": lon, "attractiveness": 1})
    table(
        ["Kandidat", "Lage", "vom Zentrum"],
        [[c["label"], f"{c['lat']:.4f}, {c['lon']:.4f}", f"{km_from_center(c['lat'], c['lon']):.1f} km"] for c in candidates],
    )

    step(6, "Was würde ein neuer Markt gewinnen?")
    rows, results = [], {}
    for candidate in candidates:
        data = await huff(demo, candidate, limit=1, shown=f"`candidate`: {candidate['label']}")
        c = data["candidate"]
        results[candidate["label"]] = c
        victim = c["takes_most_from"][0] if c["takes_most_from"] else None
        rows.append(
            [
                candidate["label"],
                c["expected_demand"],
                f"{c['market_share'] * 100:.1f} %",
                f"{c['rank_among_stores']} von {data['summary']['stores'] + 1}",
                f"{victim['name'] or 'ohne Namen'} (−{victim['share_lost'] * 100:.0f} %)" if victim else None,
            ]
        )
    table(["Kandidat", "erwartete Nachfrage", "Marktanteil", "Rang", "verliert am meisten"], rows)
    at_edge = [c["label"] for c in candidates if km_from_center(c["lat"], c["lon"]) > RADIUS_KM - 2]
    if at_edge:
        note(
            f"Weniger als 2 km vom Rand des Gebiets (Radius {RADIUS_KM} km) liegen: "
            + "; ".join(at_edge)
            + ". Nachfrage jenseits des Rands zählt nicht mit; ihre erwartete "
            "Nachfrage ist deshalb zu niedrig, Anteil und Rang sind unsicher."
        )

    step(7, "Wie stark hängt das an den Annahmen?")
    best = max(candidates, key=lambda c: results[c["label"]]["expected_demand"])
    agent(
        f"Für den stärksten Kandidaten ({best['label']}) variiere ich beta: Wie "
        "stark schreckt Entfernung ab?"
    )
    rows = []
    for beta in (1.5, 2.0, 3.0):
        data = await huff(demo, best, limit=1, beta=beta, shown=f"`{{\"beta\": {beta}}}`")
        rows.append([beta, data["candidate"]["expected_demand"], f"{data['candidate']['market_share'] * 100:.1f} %", data["candidate"]["rank_among_stores"]])
    table(["beta", "erwartete Nachfrage", "Marktanteil", "Rang"], rows)

    demo.limits(
        8,
        [
            HOUSING_LIMIT,
            EDGE_LIMIT,
            "Alle Märkte haben dieselbe Attraktivität. Ein Discounter und ein "
            "Vollsortimenter zählen gleich, Verkaufsfläche und Parkplätze fehlen.",
            "alpha und beta sind nicht an beobachtetem Verhalten kalibriert. Die "
            "Anteile sind Schätzungen; Schritt 7 zeigt, wie stark sie schwanken.",
        ],
    )


# -- 08 childcare coverage (2SFCA) -----------------------------------------------


async def kita(demo: Demo) -> None:
    await compose(
        demo,
        "Kita-Versorgung Erfurt",
        "Wo ist das Angebot an Kitas im Verhältnis zu den Wohnlagen knapp?",
        "Angebot sind die Kindergärten, mit der Platzzahl aus dem Tag `capacity`, "
        "wo er eingetragen ist. Nachfrage sind näherungsweise die Wohngebäude.",
        [
            dict(key="angebot", name="Kitas", tags={"amenity": "kindergarten"}, value_tag="capacity", reach_m=1000, max_count=2, weight=1, why="Angebot, Größe aus `capacity`"),
            HOUSING,
            STOPS_FOR_NAMES,
        ],
    )
    demo.require("angebot", "wohnen")

    step(4, "Versorgung im Überblick")
    agent(
        "Zwei-Schritt-Einzugsbereichsmethode (2SFCA), Einzugsbereich 1000 m, "
        "nähere Kitas zählen mehr."
    )
    data = await gaps(demo, 1000, "gaussian", 30)
    summary = data["summary"]
    summary_table(summary, {"facilities": "Kitas", "total_capacity": "Summe der Kapazität", "demand_cells": "Zellen mit Nachfrage", "total_demand": "Nachfrage gesamt (Gebäude × Geschosse)", "share_of_demand_without_access": "Anteil der Nachfrage ohne Kita in 1000 m"})
    mean_capacity = summary["total_capacity"] / summary["facilities"]
    if mean_capacity < 10:
        note(
            f"Summe der Kapazität {summary['total_capacity']} bei "
            f"{summary['facilities']} Kitas: Das Tag `capacity` ist kaum gepflegt, "
            "fast jede Kita zählt als 1. Die Auswertung vergleicht also im "
            "Wesentlichen die Zahl der Einrichtungen mit der Nachfrage, nicht "
            "die Zahl der Plätze."
        )

    step(5, "Wo ist es knapp, wo gut?")
    rows, at_edge = [], []
    for kind, key in (("unterversorgt", "underserved_cells"), ("gut versorgt", "best_served_cells")):
        for cell in distinct_areas(data[key], 3, 1000):
            place = await demo.near(cell["lat"], cell["lon"])
            km = km_from_center(cell["lat"], cell["lon"])
            if cell["accessibility"] and km > RADIUS_KM - 2:
                at_edge.append(place)
            rows.append([kind, place, f"{km:.1f} km", cell["demand"], cell["accessibility"]])
    table(["", "Lage", "vom Zentrum", "Nachfrage in der Zelle", "Erreichbarkeit (Kapazität je Nachfrage)"], rows)
    if at_edge:
        note(
            f"Weniger als 2 km vom Rand des Gebiets (Radius {RADIUS_KM} km) liegen: "
            + "; ".join(at_edge)
            + ". Die Kitas dort bekommen keine Nachfrage von jenseits des Rands "
            "zugerechnet; die Erreichbarkeit kann dort zu hoch sein."
        )

    step(6, "Welche Kitas stehen unter dem größten Druck?")
    table(
        ["Kita", "Kapazität", "Nachfrage, nach Entfernung gewichtet", "Kapazität je Nachfrage"],
        [[f"[{s['name'] or 'ohne Namen'}]({s['osm_url']})", s["capacity"], s["demand_in_catchment"], s["capacity_per_demand"]] for s in data["facilities_under_most_pressure"][:5]],
    )
    # demand_in_catchment is weighted by the decay, as in step 1 of the 2SFCA
    note(
        "Die Nachfrage ist gewichtet wie in der Berechnung: Nachfrage an der Kita zählt "
        "voll, in 500 m Entfernung etwa ein Drittel, in 1.000 m kaum noch. Sie ist deshalb "
        "kleiner als die Nachfrage im Umkreis von 1.000 m."
    )

    step(7, "Wie stark hängt das am Einzugsbereich?")
    rows = [["1000 m, gaussian", f"{summary['share_of_demand_without_access'] * 100:.1f} %"]]
    for catchment, decay in ((500, "step"), (1500, "gaussian")):
        variant = await gaps(demo, catchment, decay, 1)
        rows.append([f"{catchment} m, {decay}", f"{variant['summary']['share_of_demand_without_access'] * 100:.1f} %"])
    table(["Einzugsbereich", "Anteil der Nachfrage ohne Kita in Reichweite"], rows)

    demo.limits(
        8,
        [
            HOUSING_LIMIT + " Hier besonders: Wohngebäude sind keine Kinder im Kita-Alter.",
            "Die Erreichbarkeit ist deshalb kein Wert „Plätze je Kind“, sondern "
            "ein Vergleichsmaß zwischen Lagen derselben Stadt.",
            EDGE_LIMIT,
            "Freie Plätze, Träger, Öffnungszeiten und Wartelisten sind nicht bekannt.",
        ],
    )


# -- 09 parcel lockers -----------------------------------------------------------


async def paketstationen(demo: Demo) -> None:
    await compose(
        demo,
        "Paketstationen Erfurt",
        "Wo fehlt eine Paketstation in Laufweite, und welcher neue Standort bringt am meisten?",
        "Paketstationen stehen nicht im Katalog, in OpenStreetMap aber schon "
        "(`amenity=parcel_locker`). Nachfrage sind näherungsweise die Wohngebäude.",
        [
            dict(key="angebot", name="Paketstationen", tags={"amenity": "parcel_locker"}, reach_m=500, max_count=1, weight=1, why="bestehendes Netz, alle Betreiber"),
            HOUSING,
            STOPS_FOR_NAMES,
        ],
    )
    demo.require("angebot", "wohnen")

    step(4, "Wie viel Nachfrage hat keine Station in Laufweite?")
    agent("Laufweite setze ich auf 500 m Luftlinie; innerhalb zählt jede Station gleich.")
    data = await gaps(demo, 500, "step", 40)
    summary = data["summary"]
    summary_table(summary, {"facilities": "Paketstationen", "total_demand": "Nachfrage gesamt (Gebäude × Geschosse)", "share_of_demand_without_access": "Anteil der Nachfrage ohne Station in 500 m"})

    step(5, "Drei Kandidaten in den größten Lücken")
    empty = [c for c in data["underserved_cells"] if c["accessibility"] == 0]
    candidates = []
    for cell in distinct_areas(empty or data["underserved_cells"], 3, 1000):
        place = await demo.near(cell["lat"], cell["lon"])
        candidates.append({"label": place, "lat": cell["lat"], "lon": cell["lon"], "attractiveness": 1})
    agent(
        "Je Kandidat frage ich: Wie viel Nachfrage läge neu in Laufweite, und "
        "wie viel würde die Station insgesamt anziehen?"
    )
    rows = []
    for candidate in candidates:
        result = await huff(demo, candidate, limit=1, max_distance_m=500, shown=f"`candidate`: {candidate['label']}, `max_distance_m`: 500")
        c = result["candidate"]
        rows.append([candidate["label"], c["newly_served_demand"], f"{c['newly_served_demand'] / summary['total_demand'] * 100:.1f} %", c["expected_demand"]])
    rows.sort(key=lambda row: -row[1])
    table(["Kandidat", "neu versorgte Nachfrage", "Anteil an der Gesamtnachfrage", "erwartete Nachfrage der Station"], rows)

    step(6, "Welche bestehenden Stationen sind am stärksten belastet?")
    table(
        ["Station", "Nachfrage in 500 m", "Kapazität je Nachfrage"],
        [[f"[{s['name'] or 'ohne Namen'}]({s['osm_url']})", s["demand_in_catchment"], s["capacity_per_demand"]] for s in data["facilities_under_most_pressure"][:5]],
    )

    demo.limits(
        7,
        [
            HOUSING_LIMIT,
            EDGE_LIMIT,
            "Alle Betreiber liegen in einer Schicht. Für ein einzelnes Netz "
            "müsste man nach Betreiber trennen oder die eigenen Standorte hochladen.",
            "Fachzahl, Auslastung und Sendungsmengen sind nicht bekannt; jede "
            "Station zählt als 1.",
        ],
    )


# -- 10 local marketing ----------------------------------------------------------

AUDIENCES = {
    "studierende": {"description": "Orte, die Studierende aufsuchen.", "weights": {"hochschulen": 3, "bars": 2, "cafes": 2, "bibliotheken": 1, "fitness": 1, "oepnv": 1}},
    "familien": {"description": "Orte, die Familien mit Kindern aufsuchen.", "weights": {"kitas": 3, "schulen": 2, "spiel": 2, "lebensmittel": 2, "oepnv": 1}},
}


async def marketing(demo: Demo) -> None:
    await compose(
        demo,
        "Lokales Marketing Erfurt",
        "In welchen Lagen häufen sich Orte, die eine Zielgruppe aufsucht?",
        "Ich stelle einen Stapel für zwei Zielgruppen zusammen. Welche Schicht "
        "für wen zählt, legen danach die Profile fest.",
        [
            dict(key="hochschulen", name="Hochschulen", catalog="higher_education"),
            dict(key="bibliotheken", name="Bibliotheken", catalog="libraries"),
            dict(key="cafes", name="Cafés", catalog="cafes"),
            dict(key="bars", name="Bars und Kneipen", catalog="nightlife"),
            dict(key="fitness", name="Fitnessstudios", tags={"leisure": "fitness_centre"}, reach_m=1000, max_count=2),
            dict(key="kitas", name="Kitas", catalog="childcare"),
            dict(key="schulen", name="Schulen", catalog="schools"),
            dict(key="spiel", name="Spiel- und Sportplätze", catalog="playgrounds_and_sports"),
            dict(key="lebensmittel", name="Lebensmittel", catalog="groceries"),
            dict(key="oepnv", name="ÖPNV-Haltestellen", catalog="public_transport"),
        ],
    )

    step(4, "Zwei Zielgruppen als Profile")
    await set_profiles(demo, AUDIENCES)

    step(5, "Die drei stärksten Lagen je Zielgruppe")
    agent("Je Profil die besten Zellen, zusammengefasst zu Lagen mit mindestens 800 m Abstand.")
    rows = []
    for name in AUDIENCES:
        data = await demo.call("geoqb_top_cells", {"stack_id": demo.stack_id, "limit": 40, "profile": name})
        for rank, cell in enumerate(distinct_areas(data["cells"], 3, 800), start=1):
            rows.append([name, rank, await demo.near(cell["lat"], cell["lon"]), cell["score"], contributions(cell["breakdown"])])
    table(["Zielgruppe", "Rang", "Lage", "Score", "stärkste Beiträge (Potenzial)"], rows)

    step(6, "Wo unterscheiden sich die Zielgruppen am stärksten?")
    data = await demo.call(
        "geoqb_compare_profiles",
        {"stack_id": demo.stack_id, "profile_a": "studierende", "profile_b": "familien", "limit": 3},
    )
    out(
        f"{data['cells_evaluated']} Zellen verglichen. Korrelation der beiden Karten: "
        f"{data['correlation']}, mittlere Abweichung {data['mean_absolute_difference']}."
    )
    out()
    rows = []
    for favored, key in (("studierende", "cells_where_a_scores_higher"), ("familien", "cells_where_b_scores_higher")):
        for cell in data[key]:
            rows.append([favored, await demo.near(cell["lat"], cell["lon"]), cell["score_a"], cell["score_b"]])
    table(["klar stärker für", "Lage", "Score studierende", "Score familien"], rows)

    demo.limits(
        7,
        [
            "Das sind Lagen mit vielen passenden Einrichtungen, keine "
            "Passantenzahlen. GeoQB weiß nicht, wie viele Menschen dort "
            "vorbeikommen, wann, und ob sie zur Zielgruppe gehören.",
            "Eine Reichweite oder ein Tausend-Kontakt-Preis lässt sich daraus "
            "nicht ableiten. Dafür braucht es Frequenzdaten, die man als eigene "
            "Schicht hochladen könnte.",
        ],
    )


# -- registry -------------------------------------------------------------------

DEMOS = [
    ("02-vertrieb", "Vertriebsleitung B2B", vertrieb, "Vertriebsgebiete: Wo liegen die meisten Praxen und Apotheken?",
     "**Zielgruppe:** Vertriebsleitung. **Frage:** Ein Anbieter von Praxissoftware plant Besuchstage. In welchen Gebieten erreicht der Außendienst die meisten Praxen auf engem Raum?"),
    ("03-inserate", "Produktleitung Immobilienportal", inserate, "Inserate anreichern: Umgebungstext und Lage-Score",
     "**Zielgruppe:** Produktleitung eines Immobilienportals. **Frage:** Kann ein Agent zu jedem Inserat automatisch beschreiben, was in der Umgebung liegt, mit Zahlen statt Floskeln?"),
    ("04-kaeuferprofile", "Marketing Immobilien", kaeuferprofile, "Dieselbe Wohnung, andere Käufer: Profile im Vergleich",
     "**Zielgruppe:** Marketing und Produkt eines Immobilienportals. **Frage:** Wie gut passt dieselbe Wohnung zu einer Familie, zu Studierenden und zu älteren Menschen?"),
    ("05-veranstaltung", "Operations und HR", veranstaltung, "Tagung und Offsite: Welcher Ort hat alles in Laufweite?",
     "**Zielgruppe:** Operations, HR, Veranstaltungsplanung. **Frage:** Fünf mögliche Veranstaltungsorte: Wo sind Unterkunft, Essen und Anreise am besten?"),
    ("06-buero", "Geschäftsführung und HR", buero, "Bürostandort: Welche Adresse passt zum Team?",
     "**Zielgruppe:** Geschäftsführung und HR. **Frage:** Vier Adressen stehen zur Wahl. Welche passt zu Pendlern, zu Eltern und zu denen, die Ausgleich suchen?"),
    ("07-einzelhandel", "Expansionsleitung Einzelhandel", einzelhandel, "Standortwahl: Was gewinnt ein neuer Supermarkt?",
     "**Zielgruppe:** Expansionsleitung im Einzelhandel. **Frage:** Wo ist die Nahversorgung dünn, und welchen Anteil würde ein neuer Markt dort gewinnen?"),
    ("08-kita", "Stadtverwaltung und Träger", kita, "Kita-Versorgung: Wo ist das Angebot knapp?",
     "**Zielgruppe:** Stadtverwaltung, Jugendamt, Träger. **Frage:** In welchen Wohnlagen ist das Kita-Angebot im Verhältnis zur Nachfrage knapp?"),
    ("09-paketstationen", "Logistik", paketstationen, "Paketstationen: Wo fehlt eine in Laufweite?",
     "**Zielgruppe:** Netzplanung in der Logistik. **Frage:** Wie viel Nachfrage hat keine Paketstation in Laufweite, und welcher neue Standort schließt die größte Lücke?"),
    ("10-marketing", "Marketingleitung", marketing, "Lokales Marketing: Wo häufen sich Orte der Zielgruppe?",
     "**Zielgruppe:** Marketingleitung. **Frage:** In welchen Lagen der Stadt häufen sich Orte, die Studierende oder Familien aufsuchen?"),
]


async def main() -> int:
    parser = argparse.ArgumentParser(description="One GeoQB demo per target group.")
    parser.add_argument("demo", help="name of a demo, 'all' or 'list'")
    parser.add_argument("--save", action="store_true", help="write transcripts to demo/mcp/runs/")
    parser.add_argument("--cleanup", action="store_true", help="delete each stack at the end")
    options = parser.parse_args()

    if options.demo == "list":
        for slug, group, _, title, _ in DEMOS:
            print(f"{slug:20} {group:34} {title}")
        return 0
    chosen = [d for d in DEMOS if options.demo in ("all", d[0])]
    if not chosen:
        sys.exit(f"Unknown demo {options.demo!r}. Try 'list'.")

    failures = 0
    for slug, _, scenario, title, intro in chosen:
        if options.save:
            RUNS.mkdir(exist_ok=True)
            path = RUNS / f"{slug}.md"
            with path.open("w", encoding="utf-8") as stream:
                set_output(stream)
                code = await run(title, intro, scenario, options.cleanup)
            set_output(sys.stdout)
            print(f"{slug}: {'ok' if code == 0 else 'ABBRUCH'} -> {path}")
        else:
            code = await run(title, intro, scenario, options.cleanup)
        failures += code
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
