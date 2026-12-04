from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from pipeline.config import ConfigError, load_config
from pipeline.fetch import fetch_source, make_client
from pipeline.filtering import classify, is_relevant
from pipeline.notify import notify_watchlist_hits
from pipeline.store import merge, read_json, reclassify, write_json


def cmd_validate(args: argparse.Namespace) -> int:
    load_config(args.config_dir)
    print("Konfiguration ist gültig.")
    return 0


def cmd_reclassify(args: argparse.Namespace) -> int:
    config = load_config(args.config_dir)
    kept, dropped = reclassify(
        args.data_dir,
        rescore=lambda item: classify(item, config),
        keep=lambda item: is_relevant(item, config),
    )
    print(f"{kept} Items behalten, {dropped} entfernt")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    config = load_config(args.config_dir)
    state_path = args.data_dir / "state.json"
    state = read_json(state_path, {})
    status: dict[str, dict] = {}
    relevant = []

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
            except Exception as exc:  # eine ausgefallene Quelle darf den Lauf nicht stoppen
                print(f"[{source.id}] Fehler: {exc}", file=sys.stderr)
                status[source.id] = {"ok": False, "error": str(exc)[:200]}
                continue
            state[source.id] = {"etag": result.etag, "last_modified": result.last_modified}
            status[source.id] = {"ok": True, "items": len(result.items)}
            print(f"[{source.id}] {len(result.items)} Items, nicht geändert: {result.not_modified}")
            for item in result.items:
                classified = classify(item, config)
                if is_relevant(classified, config):
                    relevant.append(classified)

        new_items = merge(args.data_dir, relevant)
        print(f"{len(relevant)} relevante Items, davon {len(new_items)} neu")

        if not args.no_notify:
            sent = notify_watchlist_hits(new_items, client)
            print(f"{sent} Benachrichtigungen gesendet")

    write_json(state_path, state)
    previous = read_json(args.data_dir / "status.json", {}).get("sources", {})
    for sid, entry in status.items():
        if entry["ok"]:
            entry["last_ok"] = datetime.now(UTC).isoformat(timespec="seconds")
        elif sid in previous and "last_ok" in previous[sid]:
            entry["last_ok"] = previous[sid]["last_ok"]
    write_json(args.data_dir / "status.json", {"sources": status})
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline")
    parser.add_argument("--config-dir", type=Path, default=Path("config"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="Konfiguration prüfen").set_defaults(func=cmd_validate)
    sub.add_parser(
        "reclassify", help="Gespeicherte Items mit der aktuellen Konfiguration neu bewerten"
    ).set_defaults(func=cmd_reclassify)
    fetch = sub.add_parser("fetch", help="Quellen abrufen und data/ aktualisieren")
    fetch.add_argument("--no-notify", action="store_true")
    fetch.set_defaults(func=cmd_fetch)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"Konfigurationsfehler:\n{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
