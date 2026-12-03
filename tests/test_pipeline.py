from datetime import UTC, datetime
from pathlib import Path

import pytest

from pipeline.config import ConfigError, load_config
from pipeline.fetch import parse_feed
from pipeline.filtering import classify, is_relevant
from pipeline.store import merge

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).parent / "fixtures" / "notebookcheck_sample.xml"
NOW = datetime(2026, 12, 3, 17, 0, tzinfo=UTC)


@pytest.fixture
def config():
    return load_config(ROOT / "config")


@pytest.fixture
def items():
    return parse_feed("notebookcheck-all", FIXTURE.read_bytes(), NOW)


def test_parse_feed_extracts_fields(items):
    assert len(items) == 4
    first = items[0]
    assert first.title.startswith("Lenovo ThinkPad T14 Gen 6 AMD review")
    assert first.category == "reviews"
    assert "<" not in first.summary
    assert first.published.tzinfo is not None


def test_classification_and_relevance(items, config):
    classified = {i.url.split("/")[-1]: classify(i, config) for i in items}
    relevant = {k for k, v in classified.items() if is_relevant(v, config)}

    thinkpad = classified["fixture-thinkpad-t14-gen6.1001.0.html"]
    assert {"thinkpad", "linux", "fingerprint"} <= set(thinkpad.tags)
    assert thinkpad.watchlist == ["ThinkPad T14 Gen 6 AMD"]

    assert relevant == {
        "fixture-thinkpad-t14-gen6.1001.0.html",
        "fixture-framework-desktop.1002.0.html",
    }
    assert "local-ai" in classified["fixture-framework-desktop.1002.0.html"].tags


def test_merge_deduplicates_and_returns_only_new(items, config, tmp_path):
    relevant = [c for i in items if is_relevant(c := classify(i, config), config)]
    first = merge(tmp_path, relevant, now=NOW)
    second = merge(tmp_path, relevant, now=NOW)
    assert len(first) == 2
    assert second == []


def test_merge_archives_old_items(items, config, tmp_path):
    relevant = [c for i in items if is_relevant(c := classify(i, config), config)]
    merge(tmp_path, relevant, now=NOW)
    later = datetime(2027, 6, 1, tzinfo=UTC)
    merge(tmp_path, [], now=later)
    assert (tmp_path / "archive" / "2026.json").exists()
    assert (tmp_path / "items.json").read_text().strip() == "[]"


def test_invalid_config_reports_file_and_field(tmp_path):
    for name in ("sources", "topics", "watchlist"):
        (tmp_path / f"{name}.yaml").write_text((ROOT / "config" / f"{name}.yaml").read_text())
    (tmp_path / "watchlist.yaml").write_text("watchlist:\n  - name: Test\n    match: []\n")
    with pytest.raises(ConfigError) as exc:
        load_config(tmp_path)
    message = str(exc.value)
    assert "watchlist.yaml" in message
    assert "match" in message


def test_yaml_syntax_error_reports_line(tmp_path):
    for name in ("sources", "topics", "watchlist"):
        (tmp_path / f"{name}.yaml").write_text((ROOT / "config" / f"{name}.yaml").read_text())
    (tmp_path / "watchlist.yaml").write_text("watchlist:\n  - name: [unclosed\n")
    with pytest.raises(ConfigError, match=r"Zeile"):
        load_config(tmp_path)
