from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlparse

import feedparser
import httpx

from pipeline.config import Source
from pipeline.models import Item, item_id

USER_AGENT = "linuxlaptopmonitor/0.1 (+https://github.com/jonashackt/linuxlaptopmonitor)"
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


@dataclass
class FetchResult:
    items: list[Item]
    not_modified: bool = False
    etag: str | None = None
    last_modified: str | None = None


_last_request: dict[str, float] = {}


def _throttle(url: str, min_interval: float) -> None:
    host = urlparse(url).netloc
    wait = _last_request.get(host, 0.0) + min_interval - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_request[host] = time.monotonic()


def clean_text(html: str, limit: int = 400) -> str:
    text = _WS.sub(" ", unescape(_TAG.sub(" ", html))).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _published(entry: feedparser.FeedParserDict) -> datetime:
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            dt = parsedate_to_datetime(raw)
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except (TypeError, ValueError):
            pass
    return datetime.now(UTC)


def parse_feed(source_id: str, content: bytes | str, now: datetime) -> list[Item]:
    parsed = feedparser.parse(content)
    items: list[Item] = []
    for entry in parsed.entries:
        url = entry.get("link")
        title = clean_text(entry.get("title", ""), limit=300)
        if not url or not title:
            continue
        tags = entry.get("tags") or []
        items.append(
            Item(
                id=item_id(url),
                source=source_id,
                title=title,
                url=url,
                published=_published(entry),
                summary=clean_text(entry.get("summary", "")),
                category=tags[0]["term"] if tags else "",
                first_seen=now,
            )
        )
    return items


def fetch_source(
    source: Source,
    client: httpx.Client,
    min_interval: float,
    etag: str | None = None,
    last_modified: str | None = None,
) -> FetchResult:
    headers = {}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    _throttle(source.url, min_interval)
    response = client.get(source.url, headers=headers)
    if response.status_code == 304:
        return FetchResult(items=[], not_modified=True, etag=etag, last_modified=last_modified)
    response.raise_for_status()
    items = parse_feed(source.id, response.content, datetime.now(UTC))
    return FetchResult(
        items=items,
        etag=response.headers.get("ETag"),
        last_modified=response.headers.get("Last-Modified"),
    )


def make_client() -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=30.0,
        follow_redirects=True,
    )
