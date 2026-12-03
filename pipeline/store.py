from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pipeline.models import Item

RECENT_DAYS = 90


def _read_items(path: Path) -> list[Item]:
    if not path.exists():
        return []
    return [Item.model_validate(x) for x in json.loads(path.read_text(encoding="utf-8"))]


def _write_items(path: Path, items: list[Item]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    items = sorted(items, key=lambda i: i.published, reverse=True)
    payload = [i.model_dump(mode="json") for i in items]
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def read_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def merge(data_dir: Path, fresh: list[Item], now: datetime | None = None) -> list[Item]:
    """Fügt neue Items hinzu, verschiebt alte ins Jahresarchiv, gibt wirklich neue Items zurück."""
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(days=RECENT_DAYS)
    current = _read_items(data_dir / "items.json")
    known = {i.id: i for i in current}
    archived_ids = {i.id for p in (data_dir / "archive").glob("*.json") for i in _read_items(p)}

    new_items: list[Item] = []
    for item in fresh:
        if item.id in known or item.id in archived_ids:
            continue
        known[item.id] = item
        new_items.append(item)

    keep = [i for i in known.values() if i.published >= cutoff]
    old = [i for i in known.values() if i.published < cutoff]

    for year in {i.published.year for i in old}:
        path = data_dir / "archive" / f"{year}.json"
        existing = {i.id: i for i in _read_items(path)}
        existing.update({i.id: i for i in old if i.published.year == year})
        _write_items(path, list(existing.values()))

    _write_items(data_dir / "items.json", keep)
    return [i for i in new_items if i.published >= cutoff]
