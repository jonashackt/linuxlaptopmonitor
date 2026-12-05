from datetime import UTC, datetime

from helpers import FIXTURES, NOW

from pipeline.fetch import parse_feed


def test_rss_fields_and_html_cleanup():
    items = parse_feed(
        "notebookcheck-all", (FIXTURES / "notebookcheck_sample.xml").read_bytes(), NOW
    )
    assert len(items) == 4
    first = items[0]
    assert first.title.startswith("Lenovo ThinkPad T14 Gen 6 AMD review")
    assert first.category == "reviews"
    assert "<" not in first.summary
    assert first.published == datetime(2026, 12, 3, 13, 45, tzinfo=UTC)


def test_atom_dates_are_parsed_not_replaced_by_now():
    items = parse_feed("computerbase", (FIXTURES / "computerbase_sample.atom").read_bytes(), NOW)
    # ISO 8601 with a UTC offset: 10:00+01:00 is 09:00 UTC, "Z" stays as it is.
    assert [i.published for i in items[:2]] == [
        datetime(2026, 12, 5, 9, 0, tzinfo=UTC),
        datetime(2026, 12, 4, 22, 15, tzinfo=UTC),
    ]
    assert all(i.published != NOW for i in items)
    assert "<" not in items[0].summary
    assert items[0].category == "Prozessoren"


def test_multiple_categories_are_kept():
    items = parse_feed("servethehome", (FIXTURES / "servethehome_sample.xml").read_bytes(), NOW)
    assert items[0].category == "Workstation, AMD"


def test_missing_date_falls_back_to_given_time():
    xml = "<rss version='2.0'><channel><item><title>x</title><link>https://e.com/1</link></item></channel></rss>"
    assert parse_feed("s", xml, NOW)[0].published == NOW
