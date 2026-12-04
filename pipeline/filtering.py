from __future__ import annotations

import re

from pipeline.config import Config, WatchEntry
from pipeline.models import Item


def _haystack(item: Item) -> str:
    return f"{item.title}\n{item.summary}".lower()


def match_watch(entry: WatchEntry, text: str) -> bool:
    return any(m.lower() in text for m in entry.match) and all(
        r.lower() in text for r in entry.require
    )


def classify(item: Item, config: Config) -> Item:
    text = _haystack(item)
    tags: list[str] = []
    score = 0
    for topic in config.topics.topics:
        if any(re.search(p, text, re.IGNORECASE) for p in topic.exclude):
            continue
        if any(re.search(p, text, re.IGNORECASE) for p in topic.patterns):
            tags.append(topic.id)
            score += topic.weight
    hits = [w.name for w in config.watchlist.watchlist if match_watch(w, text)]
    return item.model_copy(update={"tags": tags, "score": score, "watchlist": hits})


def is_relevant(item: Item, config: Config) -> bool:
    return item.score >= config.topics.min_score or bool(item.watchlist)
