from __future__ import annotations

import hashlib
from datetime import datetime

from pydantic import BaseModel, Field


class Item(BaseModel):
    id: str
    source: str
    title: str
    url: str
    published: datetime
    summary: str = ""
    category: str = ""
    tags: list[str] = Field(default_factory=list)
    score: int = 0
    classes: list[str] = Field(default_factory=list)
    kind: str = "news"
    watchlist: list[str] = Field(default_factory=list)
    first_seen: datetime


def item_id(url: str) -> str:
    return hashlib.sha1(url.strip().encode("utf-8")).hexdigest()[:16]
