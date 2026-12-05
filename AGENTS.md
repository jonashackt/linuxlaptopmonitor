# AGENTS.md

Instructions for coding agents working in this repository. Humans read the README, agents read this file.

## Language

The project language is English, even if the conversation with the maintainer is in German. This applies to commit messages, documentation, YAML comments, CLI and error messages, notification texts, test names and the UI (labels, empty states, `lang="en"`). German regex patterns for German sources are the exception: they are data, not project language.

## Purpose

"Monitor for Linux & Local AI Hardware" collects news about two kinds of hardware, filters them and publishes them as a static web page. It replaces manually filtering notebookcheck.com. The page is rebuilt daily and works on desktop and phone.

Two device classes, equally important:

- **Laptops:** high-quality, Linux-capable laptops as an alternative to the Mac. ThinkPad, Framework, HP ZBook/EliteBook, Dell Pro/Precision, Tuxedo, System76 and similar. News about laptops from any other vendor is welcome as well.
- **AI Workstations:** mini PCs, desktop workstations, personal AI servers and multi-GPU systems for local inference, typically reached from the laptop over Tailscale.

Technologies (AMD Strix Halo / Gorgon Halo, NVIDIA DGX Spark / GB10, Intel Arc / Panther Lake, ROCm, CUDA, unified memory, llama.cpp, Ollama, vLLM, inference benchmarks) are **not** a class. They are cross-cutting tags and secondary filters. Do not add a third catch-all class for "platform" news. Apple hardware may appear as a performance reference.

Avoid generic AI marketing news, irrelevant gaming PCs, phones, cloud-AI news and general model releases without a link to local hardware.

## Architecture

```
GitHub Actions (cron, daily)
  fetch job:   validate config -> tests -> pipeline fetch -> commit data/ (monitor-bot)
  build job:   Astro build from the fresh main
  deploy job:  GitHub Pages

pipeline fetch:
  re-evaluate stored items -> fetch sources -> classify -> filter -> merge into data/*.json
  -> ntfy push for new, recent watchlist hits
```

- **Pipeline:** Python 3.12+, managed with `uv`. `httpx` and `feedparser` fetch feeds, `pydantic` validates the YAML config. Modules in `pipeline/`: `config.py` (schema), `fetch.py` (feeds), `filtering.py` (classification), `store.py` (JSON storage), `notify.py` (ntfy), `cli.py` (commands).
- **Data:** JSON files under `data/` on `main`, no database. `items.json` holds the last 90 days, older items move to `archive/YYYY.json`. `state.json` stores ETag/Last-Modified per source, `status.json` the last result per source. Items are deduplicated by the hash of their URL. The path comes from `--data-dir`, so `data/` could move to its own branch later.
- **Bot commits:** the workflow commits `data/` as `monitor-bot`, only when files changed, and rebases before pushing so concurrent edits to `config/` do not collide. Commits made with the workflow token do not trigger another run.
- **Frontend:** Astro in `site/`, built statically, font Manrope bundled locally. The list is rendered at build time from `data/*.json` and works without JavaScript. A small script in `site/src/pages/index.astro` handles class tabs, filter chips with counts, search, "Today/Yesterday" labels and the "new since last visit" marker. Also an RSS feed (`rss.xml`) and a web manifest.
- **Separation:** the pipeline only writes data, the site only reads it. State that must work across devices lives in YAML in the repo; per-device state (unread marker, theme) lives in `localStorage`.

## Data model

Each item in `items.json` has: `id`, `source`, `title`, `url`, `published`, `summary` (short teaser), `category` (feed categories, comma separated), `tags` (topic ids), `score`, `classes` (device classes, primary first), `kind` (`news | review | benchmark | deal | leak`), `watchlist` (names of matching entries), `first_seen`. New fields have defaults, so older JSON files still load. An item appears once in the combined feed even if it belongs to several classes.

## Configuration (all in `config/`, editable on GitHub, also from a phone)

A commit to `config/` triggers a run. The pipeline validates all files first. On an error it stops with a readable message (YAML syntax errors with line and column, schema errors with file and field path) and the last valid site stays online.

### `topics.yaml`

- `min_score` and `class_min_score`: relevance threshold and the class threshold.
- `classes`: exactly `laptop` and `workstation` with `label` and `short` (LT, WS). Order is priority: the first class is the primary one.
- `types`: item kinds with patterns. The first match wins, everything else is `news`. `chip: true` shows a type as filter chip.
- `filters`: the filter chips on the site. Each chip is the union of one or more topics (`topics: [...]`) and belongs to a `group`. Within a group the selection is OR, across groups AND. The chips are deliberately separate from the scoring topics, so navigation does not depend on how scoring is cut.
- `topics`: scoring topics with `weight`, `patterns` (regex, case-insensitive, checked against title, teaser and feed category), optional `exclude`, `classes` and `tech`. Use single-quoted YAML strings for regexes.

Weights: a positive weight adds to the score and tags the item. **Weight 0** makes a tag-only topic (used for the Intel/AMD/NVIDIA filters), it never changes score or classes. A **negative weight** is a noise filter (phones, gaming, cloud AI, single-board computers): it lowers the score and is never tagged.

### Classification rules (`pipeline/filtering.py`)

1. The score is the sum of the weights of all matching topics.
2. **Device evidence** decides the classes: topics that name `classes` and are not `tech` (ThinkPad, mini PCs, Framework Desktop, generic laptop wording, ...). A class is assigned when its evidence reaches `class_min_score`.
3. Only if there is **no** device evidence, the classes named by `tech` topics apply. A pure technology article (ROCm, Strix Halo) therefore appears under both classes, while a mini PC with a Panther Lake chip stays a workstation item.
4. An item is relevant when its score reaches the source's `min_score` **and** it has at least one class. A watchlist hit is always relevant.
5. `kind` comes from `types`.

### `watchlist.yaml`

Entries with `name`, `match` (any term), optional `require` (all terms), `exclude` (no term) and `class`. `class` is checked against **device evidence only**, so a laptop entry does not fire for desktop news. Do not set `class` on pure technology entries (chips, DGX Spark), they carry no device evidence and would never fire.

### `sources.yaml`

Sources with `id`, optional `name` (display name on the site), `type` (feed), `url`, `enabled` and optional `min_score` (raise it for broad or noisy sources). Also `min_request_interval_seconds`, `notify_max_age_hours` and `notify_max_per_run`.

## Notifications

Push messages go through ntfy (`NTFY_TOPIC` secret, optional `NTFY_SERVER`). Rules:

- one message per item, all matching watchlist names in the text,
- only for items published within `notify_max_age_hours` (default 48), so a filter change or a new source cannot replay history,
- at most `notify_max_per_run` (default 5) individual messages, the rest becomes one summary message,
- `reclassify` and the re-evaluation at the start of `fetch` never notify.

## Sources

Prefer RSS/Atom and official APIs over HTML scraping.

### Integrated

| Source | Feed | Notes (checked 2026-12-05) |
|---|---|---|
| Notebookcheck, all articles | `https://www.notebookcheck.net/RSS-Feed-All-Articles-EN.165552.0.html` | about 7 days, no ETag, `robots.txt` only blocks `/nbcbattery/` and `/cdn-cgi/` |
| Notebookcheck, reviews | `https://www.notebookcheck.net/RSS-Feed-Notebook-Reviews.8156.0.html` | only 20 items |
| Framework blog | `https://frame.work/de/de/blog.rss` | about one post per month, 6 of 8 posts relevant, ETag supported |
| Phoronix | `https://www.phoronix.com/rss.php` | about 32 items in 3 days, 4 relevant, Last-Modified only. `robots.txt` blocks `/xml/` and some AI crawlers, the feed path is allowed |
| ServeTheHome | `https://www.servethehome.com/feed/` | only 6 items in about 5 days, 2 relevant, `min_score` 4. No `robots.txt` (404) |
| ComputerBase | `https://www.computerbase.de/rss/news.xml` | Atom, German, 50 items in 4 days, `min_score` 4. `robots.txt` blocks named SEO and AI bots, not `/rss/` |

The Notebookcheck, Phoronix and ServeTheHome feeds are short, so the pipeline has to run daily and build its own archive. None of the feeds carries structured specs.

ComputerBase gave 0 relevant items in the checked week (mostly gaming and PC components). It stays enabled because it costs one request per day and German hardware news can appear. Switch it off with `enabled: false` if it stays silent. German terms (`im test`, `angebot`, `lokale KI`, `gerücht`, ...) live in the patterns of `topics.yaml`.

### Candidates and exclusions

| Source | Feed | Notes |
|---|---|---|
| ROCm releases | `https://github.com/ROCm/ROCm/releases.atom` | few entries (3 in 6 months), high value, not yet integrated |

Not worth integrating: llama.cpp releases (one entry per build, about ten per day). r/LocalLLaMA is postponed because Reddit often blocks cloud IPs; test it from GitHub Actions first. Verify feed, `robots.txt` and terms with `curl` before enabling a source. Add one source at a time with a fixture, a test and a `preview` run.

## Rules for agents

### External sites
- Respect `robots.txt` and terms of service. Do not bypass paywalls or bot protection.
- Keep the own user agent with contact URL, the per-host rate limit (at least 2 seconds) and the ETag/Last-Modified caching.
- The repository and the site are public. Store only title, URL, date, a short teaser and extracted facts, never full third-party articles.

### Code
- Python: type annotations everywhere, `ruff` for lint and format, `pytest` for tests. Site: Astro with TypeScript, as little client-side JavaScript as possible.
- Tests run against fixtures in `tests/fixtures/`, never against the live network. Every new source gets its own fixture. Classification tests use the real `config/`, so a config change that breaks expectations is caught.
- No new dependencies without a reason. Standard library and existing packages first.
- Comments only when the why is not obvious.

### LLM use
- No mandatory LLM step. Rules decide wherever they can.
- If an LLM is ever added: structured JSON validated against a schema, results cached per item hash, extracted facts carry their source URL, missing data stays "unknown", API keys only from GitHub secrets.

### Pipeline behavior
- A failing source does not stop the run. The failure shows in the status line on the site and in the run log.
- Runs are idempotent: running twice gives the same result and no duplicate notifications.
- Configuration changes apply on the next run, because `fetch` re-evaluates stored items first. `reclassify` does the same on its own.

### Site
- Light theme by default, because the linked sites are light. The header switch toggles dark and remembers the choice in `localStorage` (`lm-theme`). The system color scheme is deliberately ignored.
- Keep the layout usable on a phone. Chips are a fixed set: chips without hits are dimmed, not hidden.
- For a local preview with other data set `MONITOR_DATA_DIR`.

## Commands

```
uv sync                                         # pipeline dependencies
uv run pytest                                   # tests
uv run ruff check . && uv run ruff format .     # lint and format
uv run python -m pipeline validate              # check config/*.yaml
uv run python -m pipeline preview               # dry run: kept items and near misses per source
uv run python -m pipeline preview --source ID   # one source, also if disabled
uv run python -m pipeline fetch --no-notify     # fetch and update data/ without notifications
uv run python -m pipeline reclassify            # re-evaluate stored items with the current config
cd site && npm install && npm run dev           # local site
cd site && npx astro check                      # type check
cd site && npm run build                        # static build into site/dist
```

Use `--data-dir /tmp/some-dir` to try the pipeline without touching `data/`. Use `preview` to tune `min_score`, weights and patterns, and to judge a new source before enabling it.

## Working agreements

- Small, self-contained changes. After a change run lint, tests, `validate` and `preview`, and check the site build for frontend changes.
- Discuss larger changes to architecture or the data model with the maintainer first.
- Never commit or push without being asked. Never edit files in `data/` by hand: they are generated by the pipeline and committed by the workflow (or by the maintainer after a pipeline run).
- `site/dist/`, `site/node_modules/` and `.venv/` are ignored.

## Setup that needs a human

- GitHub repository: Settings, Pages, source "GitHub Actions" (otherwise the deploy job fails).
- Repository secret `NTFY_TOPIC` (name of the ntfy topic, see README).

## Known limits

- Classification is keyword based. Terms that appear only in a comparison (for example "Ryzen AI Max" in an Intel article) can still match. Only an LLM step would fix this, and it is out of scope.
- Feed windows are short (Notebookcheck about 7 days, ServeTheHome about 5, Phoronix about 3). If the workflow fails for longer, items are lost.
- Laptop selection does not check per model for a fingerprint reader. The site makes no claim about it.
- A structured hardware and benchmark database is a possible later extension and not part of the current scope.
