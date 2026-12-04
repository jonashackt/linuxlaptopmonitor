from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class ConfigError(Exception):
    pass


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(_Strict):
    id: str
    type: Literal["feed"] = "feed"
    url: str
    enabled: bool = True


class SourcesConfig(_Strict):
    sources: list[Source]
    min_request_interval_seconds: float = 2.0


class Topic(_Strict):
    id: str
    label: str
    weight: int = Field(ge=0)
    patterns: list[str] = Field(min_length=1)
    exclude: list[str] = Field(default_factory=list)

    @field_validator("patterns", "exclude")
    @classmethod
    def _valid_regex(cls, patterns: list[str]) -> list[str]:
        for p in patterns:
            try:
                re.compile(p)
            except re.error as exc:
                raise ValueError(f"ungültiger regulärer Ausdruck {p!r}: {exc}") from exc
        return patterns


class TopicsConfig(_Strict):
    min_score: int = Field(ge=0)
    topics: list[Topic]


class WatchEntry(_Strict):
    name: str
    match: list[str] = Field(min_length=1)
    require: list[str] = Field(default_factory=list)
    note: str = ""


class WatchlistConfig(_Strict):
    watchlist: list[WatchEntry] = Field(default_factory=list)


class Config(BaseModel):
    sources: SourcesConfig
    topics: TopicsConfig
    watchlist: WatchlistConfig


def _load[T: BaseModel](path: Path, model: type[T]) -> T:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise ConfigError(f"{path}: Datei fehlt") from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (Zeile {mark.line + 1}, Spalte {mark.column + 1})" if mark else ""
        raise ConfigError(f"{path}: kein gültiges YAML{where}: {exc}") from exc
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        lines = [
            f"{path}: {'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()
        ]
        raise ConfigError("\n".join(lines)) from exc


def load_config(config_dir: Path) -> Config:
    return Config(
        sources=_load(config_dir / "sources.yaml", SourcesConfig),
        topics=_load(config_dir / "topics.yaml", TopicsConfig),
        watchlist=_load(config_dir / "watchlist.yaml", WatchlistConfig),
    )
