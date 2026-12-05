from datetime import UTC, datetime
from pathlib import Path

from pipeline.models import Item, item_id

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 3, 17, 0, tzinfo=UTC)


def make_item(
    title: str,
    summary: str = "",
    source: str = "notebookcheck-all",
    category: str = "",
    published: datetime = NOW,
) -> Item:
    url = f"https://example.com/{item_id(title)}"
    return Item(
        id=item_id(url),
        source=source,
        title=title,
        url=url,
        published=published,
        summary=summary,
        category=category,
        first_seen=NOW,
    )


def copy_config(target: Path) -> None:
    for name in ("sources", "topics", "watchlist"):
        (target / f"{name}.yaml").write_text((ROOT / "config" / f"{name}.yaml").read_text())
