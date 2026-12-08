"""Tag catalog endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app import catalog
from app.auth import get_current_active_user
from app.models import User

router = APIRouter(prefix="/catalog", tags=["catalog"])

# Each word of a query is looked up on its own, so a long query costs time.
MAX_QUERY_LENGTH = 100


@router.get("/tags")
async def search_tags(
    q: Optional[str] = Query(None, max_length=MAX_QUERY_LENGTH),
    topic: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
):
    """
    Find ready-made layer definitions.

    - **q**: Free text of up to 100 characters, e.g. "library" or "bibliothek".
      Each word counts as a whole word, in singular or plural ("Bibliotheken"),
      or, if it is none, as a compound ("Stadtbibliothek"). Text that is not a
      whole word also finds the names it is part of ("bibli").
    - **topic**: One of the topics listed in the answer

    The tags, polarity, reach_m, max_count and value_tag of an entry can be passed
    to layer creation as they are; add a name and a layer_type.
    """
    entries = catalog.search(query=q, topic=topic)
    return {
        "topics": catalog.topics(),
        "count": len(entries),
        "entries": [
            {
                "id": entry["id"],
                "topic": entry["topic"],
                "label": entry["label"],
                "tags": entry["tags"],
                "polarity": entry["polarity"],
                "reach_m": entry["reach_m"],
                "max_count": entry["max_count"],
                "value_tag": entry.get("value_tag"),
            }
            for entry in entries
        ],
    }
