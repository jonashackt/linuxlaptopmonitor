from __future__ import annotations

import os

import httpx

from pipeline.models import Item


def notify_watchlist_hits(items: list[Item], client: httpx.Client) -> int:
    """Schickt pro neuem Watchlist-Treffer eine ntfy-Nachricht. Gibt die Anzahl zurück."""
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return 0
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    sent = 0
    for item in items:
        if not item.watchlist:
            continue
        client.post(
            f"{server}/{topic}",
            content=item.title.encode("utf-8"),
            headers={
                "Title": "Laptop-Monitor: Watchlist-Treffer",
                "Click": item.url,
                "Tags": "laptop_computer",
            },
        ).raise_for_status()
        sent += 1
    return sent
