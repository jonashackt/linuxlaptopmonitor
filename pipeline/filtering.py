from __future__ import annotations

import re

from pipeline.config import Config, WatchEntry
from pipeline.models import Item


def _text(item: Item) -> str:
    return f"{item.title}\n{item.summary}\n{item.category}".lower()


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def match_watch(entry: WatchEntry, text: str, device_classes: list[str]) -> bool:
    return (
        any(m.lower() in text for m in entry.match)
        and all(r.lower() in text for r in entry.require)
        and not any(x.lower() in text for x in entry.exclude)
        and (entry.device_class is None or entry.device_class in device_classes)
    )


def classify(item: Item, config: Config) -> Item:
    """Scores an item and assigns tags, device classes, a kind and watchlist hits.

    Topics add their weight to the score. Topics with a weight of 0 or more are tagged (weight 0
    means tag-only). Negative topics only lower the score (noise filters).

    Device classes come from device evidence: topics that name classes and are not `tech`.
    Only when an item has no device evidence at all, the classes named by its `tech` topics
    apply, so a pure technology article is listed under every class it is relevant for.
    """
    text = _text(item)
    tags: list[str] = []
    score = 0
    device_scores = {c.id: 0 for c in config.topics.classes}
    tech_scores = {c.id: 0 for c in config.topics.classes}

    for topic in config.topics.topics:
        if _any(topic.exclude, text) or not _any(topic.patterns, text):
            continue
        score += topic.weight
        if topic.weight < 0:
            continue
        # Weight 0 topics are tag-only: they feed filters but never score or classes.
        tags.append(topic.id)
        target = tech_scores if topic.tech else device_scores
        for class_id in topic.classes:
            target[class_id] += topic.weight

    # Config order is the priority, so the first class is the primary one.
    threshold = config.topics.class_min_score
    ordered = [c.id for c in config.topics.classes]
    device_classes = [c for c in ordered if device_scores[c] >= threshold]
    classes = device_classes or [c for c in ordered if tech_scores[c] >= threshold]

    kind = next((t.id for t in config.topics.types if _any(t.patterns, text)), "news")
    hits = [w.name for w in config.watchlist.watchlist if match_watch(w, text, device_classes)]
    return item.model_copy(
        update={"tags": tags, "score": score, "classes": classes, "kind": kind, "watchlist": hits}
    )


def is_relevant(item: Item, config: Config) -> bool:
    if item.watchlist:
        return True
    return item.score >= config.min_score_for(item.source) and bool(item.classes)
