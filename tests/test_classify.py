import json

import pytest
from helpers import FIXTURES, NOW, make_item

from pipeline.fetch import parse_feed
from pipeline.filtering import classify, is_relevant


def test_fixture_feed_classification(config):
    items = parse_feed(
        "notebookcheck-all", (FIXTURES / "notebookcheck_sample.xml").read_bytes(), NOW
    )
    classified = {i.url.split("/")[-1]: classify(i, config) for i in items}
    relevant = {k for k, v in classified.items() if is_relevant(v, config)}

    thinkpad = classified["fixture-thinkpad-t14-gen6.1001.0.html"]
    assert {"thinkpad", "linux", "fingerprint"} <= set(thinkpad.tags)
    assert thinkpad.classes == ["laptop"]
    assert thinkpad.kind == "review"
    assert thinkpad.watchlist == ["ThinkPad T14 Gen 6 AMD"]

    desktop = classified["fixture-framework-desktop.1002.0.html"]
    assert desktop.classes == ["workstation"]
    assert desktop.watchlist == ["Framework Desktop"]

    assert relevant == {
        "fixture-thinkpad-t14-gen6.1001.0.html",
        "fixture-framework-desktop.1002.0.html",
    }


BOTH = ["laptop", "workstation"]


@pytest.mark.parametrize(
    ("title", "classes", "kind"),
    [
        ("Lenovo ThinkPad P16s Gen 5 review", ["laptop"], "review"),
        ("Framework Laptop 13 gets a new mainboard", ["laptop"], "news"),
        ("Framework Desktop ships with Ryzen AI Max", ["workstation"], "news"),
        (
            "Minisforum MS-S1 MAX with 192 GB unified memory and AMD Gorgon Halo",
            ["workstation"],
            "news",
        ),
        (
            "NVIDIA DGX Spark review: 128 GB unified memory for local LLMs",
            ["workstation"],
            "review",
        ),
        # Device evidence wins over technology: only the device's class applies.
        ("HP 1-liter mini PC with Panther Lake CPUs", ["workstation"], "news"),
        ("Lenovo ThinkPad P16s with Strix Halo and ROCm", ["laptop"], "news"),
        # Pure technology articles have no device evidence and are listed under both classes.
        ("llama.cpp adds ROCm optimizations for Strix Halo", BOTH, "news"),
        ("Strix Halo reaches 40 tokens per second with Qwen 3", BOTH, "benchmark"),
        ("Intel Razor Lake-AX iGPU reportedly beats Arc B390", BOTH, "leak"),
        ("Lenovo ThinkPad P14s Gen 7 AMD gets 48% price cut", ["laptop"], "deal"),
    ],
)
def test_classes_and_kind(config, title, classes, kind):
    item = classify(make_item(title), config)
    assert is_relevant(item, config)
    assert item.classes == classes
    assert item.kind == kind


def test_launch_noise_keeps_laptops_with_real_evidence(config):
    item = classify(make_item("Lenovo releases new ThinkPad laptop with Linux support"), config)
    assert is_relevant(item, config)


def test_there_is_no_third_class(config):
    assert [c.id for c in config.topics.classes] == ["laptop", "workstation"]
    item = classify(make_item("ROCm 7 improves llama.cpp on Strix Halo"), config)
    assert set(item.classes) <= {"laptop", "workstation"}
    assert len(item.classes) == len(set(item.classes))


@pytest.mark.parametrize(
    "title",
    [
        "Samsung Galaxy S27 leak shows new camera layout",
        "Gaming PC with RTX 5080 launches in white",
        "OpenAI releases GPT-5.5 with a new reasoning mode",
        "Qwen 4 released and beats Llama 5 on every benchmark",
        "New Raspberry Pi alternative offers a 9 TOPS NPU",
        "Fortnite runs on Linux through Proton in beta",
        "New mini PC with Intel N100 and 16 GB RAM",
        "Some laptop gets a 50 TOPS NPU",
        "Powerful Panther Lake NAS line arrives with 10GbE",
        "Dell releases new 15-inch laptop with Intel Wildcat Lake and up to 32 GB RAM",
        "Panther Lake-powered 14-inch Lenovo laptop launches with 120Hz display",
        "Premium lightweight laptop with 32 GB RAM goes up for preorder",
    ],
)
def test_noise_is_not_relevant(config, title):
    assert not is_relevant(classify(make_item(title), config), config)


def test_technology_topics_stay_tags_and_filters(config):
    item = classify(make_item("ROCm 7 improves llama.cpp on Strix Halo"), config)
    assert {"rocm", "local-ai", "amd-halo"} <= set(item.tags)
    assert item.classes == BOTH


def test_negative_topics_lower_the_score_but_are_never_tagged(config):
    plain = classify(make_item("Strix Halo mini PC runs local LLM"), config)
    noisy = classify(make_item("Strix Halo mini PC runs local LLM on OpenAI hardware"), config)
    assert noisy.score < plain.score
    assert "noise-cloud-ai" not in noisy.tags


def test_feed_category_counts_as_evidence(config):
    without = classify(make_item("Mini PC arrives with 192GB", ""), config)
    with_category = classify(
        make_item("Mini PC arrives with 192GB", "", category="NVIDIA, GB10"), config
    )
    assert "nvidia-gb10" in with_category.tags
    assert with_category.score > without.score


def test_kind_priority_benchmark_before_review(config):
    item = classify(make_item("Review: 40 tokens per second on Strix Halo"), config)
    assert item.kind == "benchmark"


def test_per_source_min_score_raises_the_bar(config):
    strict = config.model_copy(deep=True)
    strict.sources.sources[0].min_score = 99
    item = classify(make_item("Lenovo ThinkPad P16s Gen 5 review"), config)
    assert is_relevant(item, config)
    assert not is_relevant(item, strict)


def test_regression_items_from_before_the_class_model(config):
    entries = json.loads((FIXTURES / "regression_items.json").read_text())
    assert len(entries) == 7
    expected_primary = {
        "ThinkPad": "laptop",
        "dual RTX 5080": "workstation",
        "Razor Lake": "laptop",
    }
    for entry in entries:
        item = classify(make_item(entry["title"], entry["summary"], entry["source"]), config)
        assert is_relevant(item, config), entry["title"]
        assert item.classes, entry["title"]
        for needle, primary in expected_primary.items():
            if needle in entry["title"]:
                assert item.classes[0] == primary, entry["title"]


def test_vendor_tags_are_tag_only(config):
    with_vendor = classify(make_item("Lenovo ThinkPad P16s with AMD Ryzen AI 9 reviewed"), config)
    without = classify(make_item("Lenovo ThinkPad P16s reviewed"), config)
    assert "vendor-amd" in with_vendor.tags
    assert with_vendor.score == without.score
    assert with_vendor.classes == without.classes == ["laptop"]


def test_vendor_tag_alone_is_not_relevant(config):
    assert not is_relevant(classify(make_item("AMD announces a new Ryzen event"), config), config)


def test_generic_laptop_news_is_a_laptops_hit(config):
    item = classify(
        make_item("Colorful teases premium laptop with Panther Lake and 32 GB RAM"), config
    )
    assert is_relevant(item, config)
    assert item.classes == ["laptop"]


def test_local_ai_test_on_an_untracked_laptop_is_kept(config):
    item = classify(
        make_item(
            "Images instead of benchmarks: Testing local AI image generation on the "
            "Panther Lake-powered Acer Swift Go 14 AI",
            "I tested local AI applications on the Swift Go 14 AI laptop, including chatbots.",
        ),
        config,
    )
    assert is_relevant(item, config)
    assert item.classes == ["laptop"]


def test_fingerprint_mention_makes_a_laptop(config):
    item = classify(make_item("Acer TravelMate with fingerprint reader and Linux support"), config)
    assert item.classes == ["laptop"]
    assert is_relevant(item, config)


def test_local_ai_filter_is_a_union_of_technology_topics(config):
    local_ai = next(f for f in config.topics.filters if f.id == "local-ai")
    for title in (
        "ROCm 7.1 lands for Strix Halo",
        "192 GB unified memory mini PC with ROCm support",
        "Local LLM benchmark on a mini PC",
    ):
        item = classify(make_item(title), config)
        assert set(item.tags) & set(local_ai.topics), title


def test_processor_filters_cover_the_three_vendors(config):
    vendors = {f.id for f in config.topics.filters if f.group == "Processor"}
    assert vendors == {"intel", "amd", "nvidia"}
    assert "vendor-nvidia" in classify(make_item("GeForce RTX mini PC for local AI"), config).tags
    assert (
        "vendor-intel" in classify(make_item("Intel Core Ultra mini PC for local AI"), config).tags
    )
