from datetime import UTC, datetime, timedelta

from helpers import NOW, make_item

from pipeline.cli import main
from pipeline.filtering import classify
from pipeline.store import _read_items, merge

RELEVANT = "Lenovo ThinkPad P16s Gen 5 review"
NOISE = "Samsung Galaxy S27 leak shows new camera layout"


def classified(config, *titles, published=NOW):
    return [classify(make_item(t, published=published), config) for t in titles]


def test_merge_deduplicates_and_returns_only_new(config, tmp_path):
    items = classified(config, RELEVANT)
    assert len(merge(tmp_path, items, now=NOW)) == 1
    assert merge(tmp_path, items, now=NOW) == []


def test_same_item_twice_in_one_run_is_stored_once(config, tmp_path):
    item = classified(config, RELEVANT)[0]
    assert len(merge(tmp_path, [item, item], now=NOW)) == 1
    assert len(_read_items(tmp_path / "items.json")) == 1


def test_old_items_move_to_yearly_archive(config, tmp_path):
    merge(tmp_path, classified(config, RELEVANT), now=NOW)
    merge(tmp_path, [], now=datetime(2027, 6, 1, tzinfo=UTC))
    assert (tmp_path / "archive" / "2026.json").exists()
    assert (tmp_path / "items.json").read_text().strip() == "[]"


def run(config_dir, data_dir, *args):
    return main(["--config-dir", str(config_dir), "--data-dir", str(data_dir), *args])


def test_reclassify_drops_items_that_no_longer_match(config, tmp_path):
    from helpers import ROOT

    merge(tmp_path, classified(config, NOISE, RELEVANT), now=NOW)
    assert len(_read_items(tmp_path / "items.json")) == 2

    assert run(ROOT / "config", tmp_path, "reclassify") == 0

    remaining = _read_items(tmp_path / "items.json")
    assert [i.title for i in remaining] == [RELEVANT]


def test_reclassify_migrates_items_without_classes(config, tmp_path):
    from helpers import ROOT

    legacy = make_item(RELEVANT).model_copy(update={"classes": [], "kind": "news", "tags": []})
    merge(tmp_path, [legacy], now=NOW)

    run(ROOT / "config", tmp_path, "reclassify")

    migrated = _read_items(tmp_path / "items.json")[0]
    assert migrated.classes == ["laptop"]
    assert migrated.kind == "review"


def test_reclassify_is_idempotent(config, tmp_path):
    from helpers import ROOT

    merge(tmp_path, classified(config, RELEVANT), now=NOW)
    run(ROOT / "config", tmp_path, "reclassify")
    first = (tmp_path / "items.json").read_text()
    run(ROOT / "config", tmp_path, "reclassify")
    assert (tmp_path / "items.json").read_text() == first


def test_old_json_without_new_fields_still_loads(tmp_path):
    (tmp_path / "items.json").write_text(
        '[{"id":"a","source":"s","title":"t","url":"https://e.com","published":"2026-12-03T10:00:00Z",'
        '"summary":"","category":"","tags":["thinkpad"],"score":3,"watchlist":[],'
        '"first_seen":"2026-12-03T10:00:00Z"}]'
    )
    item = _read_items(tmp_path / "items.json")[0]
    assert item.classes == []
    assert item.kind == "news"


def test_merge_recent_cutoff_uses_published_date(config, tmp_path):
    old = NOW - timedelta(days=200)
    new_items = merge(tmp_path, classified(config, RELEVANT, published=old), now=NOW)
    assert new_items == []
    assert (tmp_path / "archive" / "2026.json").exists()
