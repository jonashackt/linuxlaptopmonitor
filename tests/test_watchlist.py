from helpers import make_item

from pipeline.filtering import classify, is_relevant


def hits(config, title, summary=""):
    return classify(make_item(title, summary), config).watchlist


def test_laptop_entry_does_not_fire_for_mini_pc_or_workstation(config):
    assert hits(config, "Minisforum mini PC with Ryzen AI Max+ PRO 395 and 128 GB") == []
    assert hits(config, "HP Z2 Mini G1a workstation with Ryzen AI Max+ PRO 395") == []


def test_laptop_entry_needs_laptop_class(config):
    # Platform news about the chip only: no laptop evidence, so no laptop hit.
    assert hits(config, "Ryzen AI Max+ PRO 395 benchmarks leak") == []


def test_laptop_entry_fires_for_laptop(config):
    names = hits(config, "HP ZBook Ultra G1a laptop with Ryzen AI Max+ PRO 395 reviewed")
    assert names == ["Ryzen AI Max+ PRO laptop", "HP ZBook Ultra G1a"]


def test_workstation_entries(config):
    assert hits(config, "Framework Desktop gets a 192GB option") == ["Framework Desktop"]
    assert hits(config, "Minisforum MS-S1 MAX price drops") == ["Minisforum MS-S1 MAX"]
    assert hits(config, "ASUS Ascent GX10 with GB10 reviewed") == ["NVIDIA DGX Spark / GB10"]


def test_require_term_is_respected(config):
    assert hits(config, "ThinkPad T14 Gen 6 AMD review") == ["ThinkPad T14 Gen 6 AMD"]
    assert hits(config, "ThinkPad T14 Gen 6 Intel review") == []


def test_watchlist_hit_is_always_relevant(config):
    item = classify(make_item("Gorgon Halo spotted"), config)
    assert item.watchlist == ["AMD Gorgon Halo"]
    assert is_relevant(item, config)
