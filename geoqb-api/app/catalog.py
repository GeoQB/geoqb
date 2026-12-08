"""
Tag catalog: which OpenStreetMap tags describe which topic.

Agents use it to pick layers without knowing the OSM tagging scheme. Each entry
is a ready-made layer definition; "polarity", "reach_m" and "max_count" are
suggestions for scoring.
"""

import re
import unicodedata
from typing import List, Optional, Set, Tuple

CATALOG = [
    # Learning places
    {
        "id": "libraries",
        "topic": "learning",
        "label": "Libraries",
        "keywords": ["bibliothek", "library", "lernort", "lesen", "books"],
        "tags": {"amenity": "library"},
        "polarity": "positive",
        "reach_m": 1500,
        "max_count": 2,
    },
    {
        "id": "higher_education",
        "topic": "learning",
        "label": "Universities and colleges",
        "keywords": ["universität", "hochschule", "university", "college", "campus"],
        "tags": {"amenity": "university|college"},
        "polarity": "positive",
        "reach_m": 2500,
        "max_count": 2,
    },
    {
        "id": "schools",
        "topic": "learning",
        "label": "Schools",
        "keywords": ["schule", "school", "gymnasium"],
        "tags": {"amenity": "school"},
        "polarity": "positive",
        "reach_m": 1500,
        "max_count": 2,
    },
    {
        "id": "adult_education",
        "topic": "learning",
        "label": "Adult education and training centers",
        "keywords": [
            "volkshochschule",
            "vhs",
            "weiterbildung",
            "training",
            "sprachschule",
            "musikschule",
            "adult education",
        ],
        "tags": {
            "amenity": "training|language_school|music_school",
            "office": "educational_institution",
        },
        "polarity": "positive",
        "reach_m": 2000,
        "max_count": 3,
    },
    {
        "id": "community_spaces",
        "topic": "learning",
        "label": "Community centers and social spaces",
        "keywords": [
            "gemeindezentrum",
            "nachbarschaft",
            "community",
            "treffpunkt",
            "begegnung",
            "social centre",
        ],
        "tags": {"amenity": "community_centre|social_centre"},
        "polarity": "positive",
        "reach_m": 1000,
        "max_count": 3,
    },
    {
        "id": "maker_and_coworking",
        "topic": "learning",
        "label": "Makerspaces, hackerspaces and coworking",
        "keywords": ["makerspace", "hackerspace", "coworking", "fablab", "werkstatt"],
        "tags": {"leisure": "hackerspace", "amenity": "coworking_space"},
        "polarity": "positive",
        "reach_m": 2000,
        "max_count": 2,
    },
    {
        "id": "museums_and_culture",
        "topic": "learning",
        "label": "Museums, galleries and arts centers",
        "keywords": ["museum", "galerie", "kultur", "arts", "ausstellung"],
        "tags": {"tourism": "museum|gallery", "amenity": "arts_centre"},
        "polarity": "positive",
        "reach_m": 1500,
        "max_count": 3,
    },
    {
        "id": "childcare",
        "topic": "learning",
        "label": "Kindergartens and childcare",
        "keywords": ["kita", "kindergarten", "childcare", "familie"],
        "tags": {"amenity": "kindergarten|childcare"},
        "polarity": "positive",
        "reach_m": 1000,
        "max_count": 2,
    },
    # Meeting and staying
    {
        "id": "cafes",
        "topic": "meeting",
        "label": "Cafés",
        "keywords": ["café", "cafe", "kaffee", "treffen", "meeting"],
        "tags": {"amenity": "cafe"},
        "polarity": "positive",
        "reach_m": 500,
        "max_count": 3,
    },
    {
        "id": "accommodation",
        "topic": "meeting",
        "label": "Hostels, hotels and guest houses",
        "keywords": ["unterkunft", "hostel", "hotel", "übernachtung", "lernreise"],
        "tags": {"tourism": "hostel|hotel|guest_house"},
        "polarity": "positive",
        "reach_m": 1500,
        "max_count": 3,
    },
    # Transport
    {
        "id": "public_transport",
        "topic": "transport",
        "label": "Public transport stops and stations",
        "keywords": ["öpnv", "haltestelle", "bahnhof", "bus", "tram", "transit"],
        "tags": {
            "public_transport": "station|stop_position|platform",
            "railway": "station|halt|tram_stop",
        },
        "polarity": "positive",
        "reach_m": 600,
        "max_count": 2,
    },
    {
        "id": "major_roads",
        "topic": "transport",
        "label": "Motorways and trunk roads",
        "keywords": ["autobahn", "schnellstraße", "lärm", "traffic", "motorway"],
        "tags": {"highway": "motorway|trunk"},
        "polarity": "negative",
        "reach_m": 500,
        "max_count": 1,
    },
    # Services
    {
        "id": "healthcare",
        "topic": "services",
        "label": "Hospitals, doctors and pharmacies",
        "keywords": ["gesundheit", "arzt", "krankenhaus", "apotheke", "health"],
        "tags": {"amenity": "hospital|clinic|doctors|pharmacy"},
        "polarity": "positive",
        "reach_m": 1500,
        "max_count": 2,
    },
    {
        "id": "groceries",
        "topic": "services",
        "label": "Supermarkets and grocery shops",
        "keywords": ["supermarkt", "einkaufen", "lebensmittel", "grocery"],
        "tags": {"shop": "supermarket|convenience|greengrocer"},
        "polarity": "positive",
        "reach_m": 800,
        "max_count": 2,
    },
    # Environment and leisure
    {
        "id": "parks",
        "topic": "environment",
        "label": "Parks and nature reserves",
        # leisure=garden is left out on purpose: in OpenStreetMap it mostly marks
        # private and allotment gardens (in Erfurt about 1,100 of 1,200 matches).
        "keywords": [
            "park",
            "grün",
            "green",
            "erholung",
            "natur",
            "parkanlage",
            "grünanlage",
            "grünfläche",
        ],
        "tags": {"leisure": "park|nature_reserve"},
        "polarity": "positive",
        "reach_m": 800,
        "max_count": 2,
    },
    {
        "id": "playgrounds_and_sports",
        "topic": "leisure",
        "label": "Playgrounds and sports facilities",
        "keywords": ["spielplatz", "sport", "playground", "bewegung"],
        "tags": {"leisure": "playground|sports_centre|pitch"},
        "polarity": "positive",
        "reach_m": 800,
        "max_count": 3,
    },
    {
        "id": "industry",
        "topic": "environment",
        "label": "Industrial areas",
        "keywords": ["industrie", "gewerbe", "industrial"],
        "tags": {"landuse": "industrial"},
        "polarity": "negative",
        "reach_m": 800,
        "max_count": 1,
    },
]


# Entries for supply-and-demand questions
CATALOG += [
    {
        "id": "pharmacies",
        "topic": "services",
        "label": "Pharmacies",
        "keywords": ["apotheke", "pharmacy", "medikamente"],
        "tags": {"amenity": "pharmacy"},
        "polarity": "positive",
        "reach_m": 1000,
        "max_count": 1,
    },
    {
        "id": "doctors",
        "topic": "services",
        "label": "Doctors and clinics",
        "keywords": ["arzt", "ärzte", "praxis", "doctor", "hausarzt"],
        "tags": {"amenity": "doctors|clinic"},
        "polarity": "positive",
        "reach_m": 1500,
        "max_count": 2,
    },
    {
        "id": "supermarkets",
        "topic": "services",
        "label": "Supermarkets",
        "keywords": ["supermarkt", "supermarket", "nahversorgung", "einzelhandel"],
        "tags": {"shop": "supermarket"},
        "polarity": "positive",
        "reach_m": 1000,
        "max_count": 2,
    },
    {
        "id": "nightlife",
        "topic": "leisure",
        "label": "Bars, pubs and nightclubs",
        "keywords": ["nachtleben", "bar", "kneipe", "club", "nightlife"],
        "tags": {"amenity": "bar|pub|nightclub"},
        # Attracts some groups and repels others; set the sign per profile
        "polarity": "positive",
        "reach_m": 600,
        "max_count": 3,
    },
    {
        "id": "residential_buildings",
        "topic": "demand",
        "label": "Residential buildings (proxy for where people live)",
        "keywords": [
            "wohnen",
            "bevölkerung",
            "einwohner",
            "nachfrage",
            "population",
            "residents",
            "demand",
        ],
        "tags": {
            "building": (
                "apartments|residential|house|detached|semidetached_house"
                "|terrace|dormitory"
            )
        },
        "polarity": "positive",
        "reach_m": 500,
        "max_count": 3,
        # A building counts with its number of floors, or 1 where OSM has none.
        # This is a rough stand-in for population, not a count of people.
        "value_tag": "building:levels",
    },
]


# Plural endings, German and English, tried when a word is not found as it is
_PLURAL_ENDINGS = ("en", "er", "es", "n", "e", "s")


def _fold(text: str) -> str:
    """Lower case without accents: "Universität" and "universitat" are equal."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _forms(word: str) -> Set[str]:
    """A word as it is and without a plural ending: "hotels" gives "hotel"."""
    forms = {word}
    for ending in _PLURAL_ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            forms.add(word[: -len(ending)])
    return forms


def _names(entry: dict) -> Set[str]:
    """The words that name an entry: id, topic, keywords and tag values."""
    names = {entry["id"], entry["topic"], *entry["keywords"]}
    for value in entry["tags"].values():
        names.update(value.split("|"))
    return {_fold(name) for name in names}


# A keyword at the start of a longer word must have at least this many letters:
# "Sportplatz" finds sports facilities, but "Parkplatz" does not find parks.
_MIN_LEADING_KEYWORD = 5


def _compound(word: str, keywords: List[Tuple[str, str]]) -> Set[str]:
    """
    Ids of the entries a compound word belongs to.

    keywords holds (folded keyword, entry id) pairs. The keyword at the end of
    the word counts first, as in "Stadtbibliothek"; only the longest one, so
    "Musikhochschule" is a "hochschule", not a "schule". Without one, a keyword
    of at least five letters at the start counts, as in "Industriegebiet".
    """
    keywords = [(k, i) for k, i in keywords if k != word]
    for found in (
        [(k, i) for k, i in keywords if word.endswith(k)],
        [
            (k, i)
            for k, i in keywords
            if word.startswith(k) and len(k) >= _MIN_LEADING_KEYWORD
        ],
    ):
        if found:
            longest = max(len(k) for k, _ in found)
            return {i for k, i in found if len(k) == longest}
    return set()


def search(query: Optional[str] = None, topic: Optional[str] = None) -> List[dict]:
    """
    Find catalog entries.

    If the whole query, in singular or plural, is an entry's id, topic, keyword
    or tag value, those entries are the answer. Otherwise each word of the query
    counts on its own: a word that is such a name finds its entries, and a word
    that is none counts as a compound, with a keyword at its end
    ("Stadtbibliothek") or, failing that, a keyword of at least five letters at
    its start ("Industriegebiet"). The query as part of a label, id, keyword or
    tag value ("bibli") counts too. So "Bushaltestelle Bibliothek" finds stops
    and libraries, while "Parkplatz" and "Sparkasse" do not find parks.

    Args:
        query: Free text in English or German.
        topic: Restrict to one topic.
    """
    entries = CATALOG
    if topic:
        entries = [e for e in entries if e["topic"] == topic.lower()]
    needle = _fold(query or "").strip()
    if not needle:
        return entries

    # Fold every name once per search, not once per word of the query
    names = {e["id"]: _names(e) for e in entries}
    found = [e for e in entries if _forms(needle) & names[e["id"]]]
    if found:
        return found

    keywords = [
        (keyword, e["id"])
        for e in entries
        for keyword in map(_fold, e["keywords"])
        if " " not in keyword
    ]
    ids: Set[str] = set()
    for word in set(re.findall(r"[^\W_]+", needle)):
        forms = _forms(word)
        named = {e["id"] for e in entries if forms & names[e["id"]]}
        ids |= named or set().union(*(_compound(form, keywords) for form in forms))
    return [
        e
        for e in entries
        if e["id"] in ids
        or needle in _fold(e["label"])
        or any(needle in name for name in names[e["id"]])
    ]


def topics() -> List[str]:
    """All topics in the catalog."""
    return sorted({entry["topic"] for entry in CATALOG})
