"""
Ready-made example stacks that any account can set up on request.

An example is a stack definition: an area, layers taken from the catalog with
the catalog's settings, profiles, and the questions the stack answers. Setting
it up creates an ordinary workspace with ordinary layers and profiles in the
caller's account. After that nothing about them is special: they can be
changed, rebuilt and deleted like any other.
"""

from typing import List, Optional

from app import catalog

EXAMPLES = [
    {
        "id": "learning-places-erfurt",
        "name": "Learning places in Erfurt",
        # Also the description of the stack that is set up
        "summary": (
            "Where in the center of Erfurt does a team planning a learning journey "
            "find places and people to visit?"
        ),
        "description": (
            "A team plans a learning journey (Lernreise) to Erfurt and looks for "
            "places where it can meet people who learn, teach and organize. The "
            "stack loads four kinds of places from OpenStreetMap around the old "
            "town and puts them on a grid of hexagons about 350 m across (H3 "
            "resolution 9). The profile lernreise says how much each kind of place "
            "matters to the team. Ranked with it, the cells within 2 km of the old "
            "town show where these places come together."
        ),
        # The old town and the districts around it; the README picture shows the
        # same center (docs/images/hero.svg)
        "area": {
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 2.0,
            "resolution": 9,
        },
        # The roles say what a layer is for; why it weighs as it does belongs to
        # the profile, which can be changed.
        "layers": [
            {
                "catalog_id": "community_spaces",
                "role": (
                    "Where local groups, clubs and initiatives meet: the team's best "
                    "chance to find people to talk to."
                ),
            },
            {
                "catalog_id": "libraries",
                "role": (
                    "Places of learning open to everyone, often with rooms for "
                    "groups and events."
                ),
            },
            {
                "catalog_id": "public_transport",
                "role": "How the team gets from one visit to the next without a car.",
            },
            {
                "catalog_id": "cafes",
                "role": "Where the team can sit down between visits.",
            },
        ],
        "profiles": [
            {
                "name": "lernreise",
                "description": (
                    "A team that plans learning journeys. People to talk to matter "
                    "most, so community centers weigh most; cafés are nice to have "
                    "and weigh least. The weights are assumptions for the example, "
                    "not measured preferences."
                ),
                # By catalog id; replaced by layer ids when the example is set up
                "weights": {
                    "community_spaces": 9,
                    "libraries": 8,
                    "public_transport": 6,
                    "cafes": 4,
                },
            }
        ],
        # Each question names the query that answers it and its arguments, which
        # are the same for the API and the MCP tools.
        "questions": [
            {
                "question": (
                    "How many places did OpenStreetMap give for each layer, and how "
                    "widely are they spread?"
                ),
                "query": "stats",
                "arguments": {},
            },
            {
                "question": "Where are the best places for the team?",
                "query": "top-cells",
                "arguments": {"profile": "lernreise", "limit": 5},
            },
            {
                "question": "What is within 500 m of the cathedral square (Domplatz)?",
                "query": "describe",
                "arguments": {"lat": 50.9776, "lon": 11.0235, "radius_m": 500},
            },
            {
                "question": (
                    "Which is the better base for the team: the cathedral square or "
                    "the main station?"
                ),
                "query": "score",
                "arguments": {
                    "profile": "lernreise",
                    "locations": [
                        {"label": "Domplatz", "lat": 50.9776, "lon": 11.0235},
                        {"label": "Hauptbahnhof", "lat": 50.9726, "lon": 11.0381},
                    ],
                },
            },
        ],
    }
]


def ids() -> List[str]:
    """Ids of all examples."""
    return [example["id"] for example in EXAMPLES]


def get(example_id: str) -> Optional[dict]:
    """An example by id, or None."""
    for example in EXAMPLES:
        if example["id"] == example_id:
            return example
    return None


def catalog_entry(catalog_id: str) -> dict:
    """The catalog entry a layer of an example is made from."""
    for entry in catalog.CATALOG:
        if entry["id"] == catalog_id:
            return entry
    raise KeyError(catalog_id)
