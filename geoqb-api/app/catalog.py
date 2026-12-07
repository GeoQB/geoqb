"""
Tag catalog: which OpenStreetMap tags describe which topic.

Agents use it to pick layers without knowing the OSM tagging scheme. Each entry
is a ready-made layer definition; "polarity", "reach_m" and "max_count" are
suggestions for scoring.
"""

from typing import List, Optional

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
        "keywords": ["park", "grün", "green", "erholung", "natur"],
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


def search(query: Optional[str] = None, topic: Optional[str] = None) -> List[dict]:
    """
    Find catalog entries.

    Args:
        query: Free text matched against label, topic, keywords and tag values.
        topic: Restrict to one topic.
    """
    entries = CATALOG
    if topic:
        entries = [e for e in entries if e["topic"] == topic.lower()]
    if query:
        needle = query.lower().strip()
        entries = [
            e
            for e in entries
            if needle in e["label"].lower()
            or needle in e["topic"]
            or needle in e["id"]
            or any(needle in keyword or keyword in needle for keyword in e["keywords"])
            or any(needle in value for value in e["tags"].values())
        ]
    return entries


def topics() -> List[str]:
    """All topics in the catalog."""
    return sorted({entry["topic"] for entry in CATALOG})
