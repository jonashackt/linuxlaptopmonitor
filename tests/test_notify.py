from datetime import timedelta

import httpx
import pytest
from helpers import NOW, make_item

from pipeline.filtering import classify
from pipeline.notify import notify_watchlist_hits


@pytest.fixture
def sent():
    return []


@pytest.fixture
def client(sent):
    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def topic(monkeypatch):
    monkeypatch.setenv("NTFY_TOPIC", "test-topic")
    monkeypatch.delenv("NTFY_SERVER", raising=False)


def hit(config, title, age_hours=1):
    item = classify(make_item(title, published=NOW - timedelta(hours=age_hours)), config)
    assert item.watchlist, title
    return item


def send(client, items, max_age=48, cap=5):
    return notify_watchlist_hits(items, client, NOW, max_age, cap)


def test_one_message_per_item_even_with_several_watchlist_names(config, client, sent):
    item = hit(config, "HP ZBook Ultra G1a laptop with Ryzen AI Max+ PRO 395 reviewed")
    assert len(item.watchlist) == 2
    assert send(client, [item]) == 1
    body = sent[0].content.decode()
    assert "Ryzen AI Max+ PRO laptop" in body
    assert "HP ZBook Ultra G1a" in body
    assert sent[0].url == "https://ntfy.sh/test-topic"


def test_old_items_are_not_announced(config, client, sent):
    assert send(client, [hit(config, "Framework Desktop gets a 192GB option", age_hours=72)]) == 0
    assert sent == []


def test_cap_collapses_the_rest_into_one_summary(config, client, sent):
    items = [hit(config, f"Framework Desktop batch {n} ships", age_hours=n) for n in range(1, 9)]
    assert send(client, items, cap=3) == 4
    assert len(sent) == 4
    assert "5 more watchlist hits" in sent[-1].content.decode()


def test_newest_items_are_sent_first(config, client, sent):
    older = hit(config, "Framework Desktop older news", age_hours=10)
    newer = hit(config, "Framework Desktop newer news", age_hours=1)
    send(client, [older, newer], cap=1)
    assert "newer" in sent[0].content.decode()


def test_items_without_watchlist_hit_are_ignored(config, client, sent):
    plain = classify(make_item("Lenovo ThinkPad P16s Gen 5 review"), config)
    assert send(client, [plain]) == 0


def test_no_topic_means_no_requests(config, client, sent, monkeypatch):
    monkeypatch.delenv("NTFY_TOPIC")
    assert send(client, [hit(config, "Framework Desktop gets a 192GB option")]) == 0
    assert sent == []


def test_tag_follows_primary_class(config, client, sent):
    send(client, [hit(config, "Framework Desktop gets a 192GB option")])
    assert sent[0].headers["Tags"] == "desktop_computer"
