import pytest
import yaml
from helpers import ROOT, copy_config

from pipeline.config import ConfigError, load_config


def edit(tmp_path, name, mutate):
    copy_config(tmp_path)
    path = tmp_path / f"{name}.yaml"
    data = yaml.safe_load(path.read_text())
    mutate(data)
    path.write_text(yaml.safe_dump(data))


def test_repository_config_is_valid():
    config = load_config(ROOT / "config")
    assert [c.id for c in config.topics.classes] == ["laptop", "workstation"]


def test_schema_error_reports_file_and_field(tmp_path):
    copy_config(tmp_path)
    (tmp_path / "watchlist.yaml").write_text("watchlist:\n  - name: Test\n    match: []\n")
    with pytest.raises(ConfigError) as exc:
        load_config(tmp_path)
    assert "watchlist.yaml" in str(exc.value)
    assert "match" in str(exc.value)


def test_yaml_syntax_error_reports_line(tmp_path):
    copy_config(tmp_path)
    (tmp_path / "watchlist.yaml").write_text("watchlist:\n  - name: [unclosed\n")
    with pytest.raises(ConfigError, match=r"line \d+"):
        load_config(tmp_path)


def test_negative_weights_are_allowed():
    config = load_config(ROOT / "config")
    assert any(t.weight < 0 for t in config.topics.topics)


def test_unknown_class_on_topic_is_rejected(tmp_path):
    edit(tmp_path, "topics", lambda d: d["topics"][0].update(classes=["tablet"]))
    with pytest.raises(ConfigError, match="unknown classes: tablet"):
        load_config(tmp_path)


def test_unknown_class_on_watchlist_is_rejected(tmp_path):
    edit(tmp_path, "watchlist", lambda d: d["watchlist"][0].update({"class": "tablet"}))
    with pytest.raises(ConfigError, match="unknown class 'tablet'"):
        load_config(tmp_path)


def test_duplicate_topic_ids_are_rejected(tmp_path):
    edit(tmp_path, "topics", lambda d: d["topics"].append(dict(d["topics"][0])))
    with pytest.raises(ConfigError, match="duplicate topic ids"):
        load_config(tmp_path)


def test_invalid_regex_is_rejected(tmp_path):
    edit(tmp_path, "topics", lambda d: d["topics"][0].update(patterns=["(unclosed"]))
    with pytest.raises(ConfigError, match="invalid regular expression"):
        load_config(tmp_path)


def test_duplicate_source_ids_are_rejected(tmp_path):
    edit(tmp_path, "sources", lambda d: d["sources"].append(dict(d["sources"][0])))
    with pytest.raises(ConfigError, match="duplicate source ids"):
        load_config(tmp_path)


def test_min_score_per_source(tmp_path):
    def mutate(d):
        d["sources"][0]["min_score"] = 5

    edit(tmp_path, "sources", mutate)
    config = load_config(tmp_path)
    assert config.min_score_for("notebookcheck-all") == 5
    assert config.min_score_for("notebookcheck-reviews") == config.topics.min_score
    assert config.min_score_for("unknown") == config.topics.min_score


def test_filter_with_unknown_topic_is_rejected(tmp_path):
    edit(tmp_path, "topics", lambda d: d["filters"][0].update(topics=["does-not-exist"]))
    with pytest.raises(ConfigError, match="unknown topics: does-not-exist"):
        load_config(tmp_path)


def test_duplicate_filter_ids_are_rejected(tmp_path):
    edit(tmp_path, "topics", lambda d: d["filters"].append(dict(d["filters"][0])))
    with pytest.raises(ConfigError, match="duplicate filter ids"):
        load_config(tmp_path)


def test_filters_reference_existing_topics_and_have_groups():
    config = load_config(ROOT / "config")
    topic_ids = {t.id for t in config.topics.topics}
    assert config.topics.filters
    for f in config.topics.filters:
        assert f.group
        assert set(f.topics) <= topic_ids


def test_weight_zero_topics_are_allowed():
    config = load_config(ROOT / "config")
    assert any(t.weight == 0 for t in config.topics.topics)


def test_sources_have_display_names():
    config = load_config(ROOT / "config")
    assert all(s.name for s in config.sources.sources)
    names = {s.id: s.name for s in config.sources.sources}
    assert names["framework-blog"] == "Framework Blog"
