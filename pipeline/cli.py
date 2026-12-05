from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pipeline.config import Config, ConfigError, load_config
from pipeline.fetch import fetch_source, make_client
from pipeline.filtering import classify, is_relevant
from pipeline.models import Item
from pipeline.notify import notify_watchlist_hits
from pipeline.store import merge, read_json, reclassify, write_json


def cmd_validate(args: argparse.Namespace) -> int:
    load_config(args.config_dir)
    print("Configuration is valid.")
    return 0


def _reclassify(config: Config, data_dir: Path) -> tuple[int, int]:
    return reclassify(
        data_dir,
        rescore=lambda item: classify(item, config),
        keep=lambda item: is_relevant(item, config),
    )


def cmd_reclassify(args: argparse.Namespace) -> int:
    kept, dropped = _reclassify(load_config(args.config_dir), args.data_dir)
    print(f"{kept} items kept, {dropped} removed")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    config = load_config(args.config_dir)
    # Re-evaluate stored items first so config changes apply without a manual step.
    kept, dropped = _reclassify(config, args.data_dir)
    print(f"Re-evaluated stored items: {kept} kept, {dropped} removed")

    state_path = args.data_dir / "state.json"
    state = read_json(state_path, {})
    status: dict[str, dict] = {}
    relevant: list[Item] = []

    with make_client() as client:
        for source in config.sources.sources:
            if not source.enabled:
                continue
            cache = state.get(source.id, {})
            try:
                result = fetch_source(
                    source,
                    client,
                    config.sources.min_request_interval_seconds,
                    cache.get("etag"),
                    cache.get("last_modified"),
                )
            except Exception as exc:  # one failing source must not stop the run
                print(f"[{source.id}] error: {exc}", file=sys.stderr)
                status[source.id] = {"ok": False, "error": str(exc)[:200]}
                continue
            state[source.id] = {"etag": result.etag, "last_modified": result.last_modified}
            status[source.id] = {"ok": True, "items": len(result.items)}
            print(f"[{source.id}] {len(result.items)} items, not modified: {result.not_modified}")
            for item in result.items:
                classified = classify(item, config)
                if is_relevant(classified, config):
                    relevant.append(classified)

        new_items = merge(args.data_dir, relevant)
        print(f"{len(relevant)} relevant items, {len(new_items)} new")

        if not args.no_notify:
            sent = notify_watchlist_hits(
                new_items,
                client,
                datetime.now(UTC),
                config.sources.notify_max_age_hours,
                config.sources.notify_max_per_run,
            )
            print(f"{sent} notifications sent")

    write_json(state_path, state)
    previous = read_json(args.data_dir / "status.json", {}).get("sources", {})
    for sid, entry in status.items():
        if entry["ok"]:
            entry["last_ok"] = datetime.now(UTC).isoformat(timespec="seconds")
        elif sid in previous and "last_ok" in previous[sid]:
            entry["last_ok"] = previous[sid]["last_ok"]
    write_json(args.data_dir / "status.json", {"sources": status})
    return 0


def _preview_line(sign: str, item: Item) -> str:
    classes = "/".join(item.classes) or "-"
    return f"  {sign} {item.score:>2} {classes:<20} {item.kind:<9} {item.title[:80]}"


def cmd_preview(args: argparse.Namespace) -> int:
    """Dry run: fetches sources and shows what would be kept and the closest rejections."""
    config = load_config(args.config_dir)
    with make_client() as client:
        for source in config.sources.sources:
            if args.source and source.id != args.source:
                continue
            if not source.enabled and not args.source:
                continue
            try:
                items = fetch_source(
                    source, client, config.sources.min_request_interval_seconds
                ).items
            except httpx.HTTPError as exc:
                print(f"[{source.id}] error: {exc}", file=sys.stderr)
                continue
            classified = [classify(i, config) for i in items]
            kept = [i for i in classified if is_relevant(i, config)]
            rejected = sorted(
                (i for i in classified if not is_relevant(i, config) and i.score > 0),
                key=lambda i: -i.score,
            )
            print(
                f"\n[{source.id}] {len(items)} items, {len(kept)} relevant "
                f"(min score {config.min_score_for(source.id)})"
            )
            for i in kept:
                print(_preview_line("+", i))
            if rejected:
                print(f"  closest rejections (top {args.near}):")
                for i in rejected[: args.near]:
                    print(_preview_line("-", i))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline")
    parser.add_argument("--config-dir", type=Path, default=Path("config"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="check the configuration").set_defaults(func=cmd_validate)
    sub.add_parser(
        "reclassify", help="re-evaluate stored items with the current configuration"
    ).set_defaults(func=cmd_reclassify)
    fetch = sub.add_parser("fetch", help="fetch sources and update the data directory")
    fetch.add_argument("--no-notify", action="store_true")
    fetch.set_defaults(func=cmd_fetch)
    preview = sub.add_parser("preview", help="dry run: show kept items and near misses")
    preview.add_argument("--source", help="only this source id (also works for disabled sources)")
    preview.add_argument("--near", type=int, default=10, help="number of near misses to show")
    preview.set_defaults(func=cmd_preview)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"Configuration error:\n{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
