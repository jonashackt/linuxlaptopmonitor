import json

import httpx
import pytest
from helpers import FIXTURES, NOW, copy_config, make_item

from pipeline.cli import main
from pipeline.config import Source
from pipeline.fetch import fetch_source, parse_feed
from pipeline.filtering import classify, is_relevant


def relevant_titles(config, source_id, fixture):
    items = parse_feed(source_id, (FIXTURES / fixture).read_bytes(), NOW)
    return {i.title: i for i in map(lambda i: classify(i, config), items) if is_relevant(i, config)}


def test_framework_blog(config):
    hits = relevant_titles(config, "framework-blog", "framework_blog_sample.xml")
    assert set(hits) == {
        "192GB Framework Desktop open for pre-order",
        "Framework Laptop 12, now with Core Series 3",
    }
    assert hits["192GB Framework Desktop open for pre-order"].classes == ["workstation"]
    assert hits["Framework Laptop 12, now with Core Series 3"].classes == ["laptop"]


def test_phoronix(config):
    hits = relevant_titles(config, "phoronix", "phoronix_sample.xml")
    assert set(hits) == {
        "TLMI: Lenovo Preps New Linux Driver Ahead Of 2027 ThinkPads",
        "Revisiting AMD Ryzen AI Max+ Strix Halo With The HP ZBook Ultra G1a",
    }
    zbook = hits["Revisiting AMD Ryzen AI Max+ Strix Halo With The HP ZBook Ultra G1a"]
    assert zbook.classes == ["laptop"]
    assert zbook.kind == "benchmark"
    assert "Ryzen AI Max+ PRO laptop" not in zbook.watchlist  # plain "Max+", not "Max+ PRO"
    assert zbook.watchlist == ["HP ZBook Ultra G1a"]


def test_servethehome_uses_a_higher_threshold(config):
    assert config.min_score_for("servethehome") == 4
    hits = relevant_titles(config, "servethehome", "servethehome_sample.xml")
    assert set(hits) == {"GMKtec EVO-X5 Pro Review 192GB AMD Gorgon Halo Arrives with 10GbE"}
    assert next(iter(hits.values())).classes == ["workstation"]


def test_computerbase_german_articles(config):
    assert config.min_score_for("computerbase") == 4
    hits = relevant_titles(config, "computerbase", "computerbase_sample.atom")
    assert set(hits) == {
        "Minisforum MS-S1 MAX: Mini-PC mit Gorgon Halo und 192 GB Unified Memory im Test",
        "Lokale KI: Neuer Mini-PC mit Ryzen AI Max+ 395 und 128 GB Unified Memory",
    }
    review = hits["Minisforum MS-S1 MAX: Mini-PC mit Gorgon Halo und 192 GB Unified Memory im Test"]
    assert review.kind == "review"
    assert review.classes == ["workstation"]
    assert "Minisforum MS-S1 MAX" in review.watchlist


@pytest.mark.parametrize(
    ("title", "kind"),
    [
        ("ThinkPad X1: Das Notebook im Test", "review"),
        ("ThinkPad X1: Angebot mit 300 Euro Rabatt", "deal"),
        ("ThinkPad X1: Gerücht zum Nachfolger", "leak"),
    ],
)
def test_german_types(config, title, kind):
    assert classify(make_item(title), config).kind == kind


def test_all_configured_sources_are_enabled_feeds(config):
    ids = {s.id for s in config.sources.sources if s.enabled}
    assert {"framework-blog", "phoronix", "servethehome", "computerbase"} <= ids


def test_conditional_request_headers_and_not_modified():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(304)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    source = Source(id="s", url="https://example.com/feed")
    result = fetch_source(
        source, client, 0, etag='W/"abc"', last_modified="Sat, 05 Dec 2026 12:00:00 GMT"
    )
    assert result.not_modified
    assert result.items == []
    assert seen[0]["If-None-Match"] == 'W/"abc"'
    assert seen[0]["If-Modified-Since"] == "Sat, 05 Dec 2026 12:00:00 GMT"
    assert (result.etag, result.last_modified) == ('W/"abc"', "Sat, 05 Dec 2026 12:00:00 GMT")


def run_fetch(monkeypatch, tmp_path, handler, sources_yaml):
    copy_config(tmp_path)
    (tmp_path / "sources.yaml").write_text(sources_yaml)
    # A fresh client per call, because the CLI closes the one it uses.
    monkeypatch.setattr(
        "pipeline.cli.make_client", lambda: httpx.Client(transport=httpx.MockTransport(handler))
    )
    data = tmp_path / "data"
    code = main(["--config-dir", str(tmp_path), "--data-dir", str(data), "fetch", "--no-notify"])
    return code, data


SOURCES = """
min_request_interval_seconds: 0
sources:
  - {id: framework-blog, url: https://frame.work/blog.rss}
  - {id: broken, url: https://broken.example.com/feed}
  - {id: switched-off, url: https://off.example.com/feed, enabled: false}
"""


def test_failing_and_disabled_sources_do_not_stop_the_run(monkeypatch, tmp_path):
    requested = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.host)
        if request.url.host == "frame.work":
            return httpx.Response(
                200, content=(FIXTURES / "framework_blog_sample.xml").read_bytes()
            )
        return httpx.Response(500)

    code, data = run_fetch(monkeypatch, tmp_path, handler, SOURCES)

    assert code == 0
    assert "off.example.com" not in requested
    status = json.loads((data / "status.json").read_text())["sources"]
    assert status["framework-blog"]["ok"] is True
    assert status["broken"]["ok"] is False
    assert "switched-off" not in status
    titles = [i["title"] for i in json.loads((data / "items.json").read_text())]
    assert "192GB Framework Desktop open for pre-order" in titles
    assert len(titles) == 2


def test_running_fetch_twice_adds_nothing_new(monkeypatch, tmp_path, capsys):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=(FIXTURES / "framework_blog_sample.xml").read_bytes())

    code, data = run_fetch(monkeypatch, tmp_path, handler, SOURCES.replace("broken", "b2"))
    first = (data / "items.json").read_text()
    capsys.readouterr()
    main(["--config-dir", str(tmp_path), "--data-dir", str(data), "fetch", "--no-notify"])
    assert (data / "items.json").read_text() == first
    assert "0 new" in capsys.readouterr().out
    assert json.loads(first)
