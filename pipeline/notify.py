from __future__ import annotations

import os
from datetime import datetime, timedelta

import httpx

from pipeline.models import Item

TITLE = "Linux & AI Monitor: watchlist hit"
TAGS_BY_CLASS = {"laptop": "computer", "workstation": "desktop_computer"}


def notify_watchlist_hits(
    items: list[Item],
    client: httpx.Client,
    now: datetime,
    max_age_hours: int,
    max_per_run: int,
) -> int:
    """Sends one ntfy message per recent watchlist hit and returns the number of messages.

    Items older than `max_age_hours` are skipped so that re-evaluated or newly added sources
    cannot replay history. Beyond `max_per_run` a single summary message is sent instead.
    """
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return 0
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    url = f"{server}/{topic}"
    cutoff = now - timedelta(hours=max_age_hours)

    hits = [i for i in items if i.watchlist and i.published >= cutoff]
    hits.sort(key=lambda i: i.published, reverse=True)

    sent = 0
    for item in hits[:max_per_run]:
        body = f"{item.title}\nWatchlist: {', '.join(item.watchlist)}"
        client.post(
            url,
            content=body.encode("utf-8"),
            headers={
                "Title": TITLE,
                "Click": item.url,
                "Tags": TAGS_BY_CLASS.get(item.classes[0] if item.classes else "", "computer"),
            },
        ).raise_for_status()
        sent += 1

    rest = hits[max_per_run:]
    if rest:
        body = f"{len(rest)} more watchlist hits:\n" + "\n".join(i.title for i in rest[:10])
        client.post(url, content=body.encode("utf-8"), headers={"Title": TITLE}).raise_for_status()
        sent += 1
    return sent
