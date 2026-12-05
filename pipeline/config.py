from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)


class ConfigError(Exception):
    pass


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _check_regexes(patterns: list[str]) -> list[str]:
    for p in patterns:
        try:
            re.compile(p)
        except re.error as exc:
            raise ValueError(f"invalid regular expression {p!r}: {exc}") from exc
    return patterns


class Source(_Strict):
    id: str
    name: str = ""
    type: Literal["feed"] = "feed"
    url: str
    enabled: bool = True
    min_score: int | None = Field(default=None, ge=0)


class SourcesConfig(_Strict):
    sources: list[Source]
    min_request_interval_seconds: float = 2.0
    notify_max_age_hours: int = Field(default=48, ge=1)
    notify_max_per_run: int = Field(default=5, ge=1)

    @model_validator(mode="after")
    def _unique_ids(self) -> SourcesConfig:
        ids = [s.id for s in self.sources]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"duplicate source ids: {', '.join(dupes)}")
        return self


class DeviceClass(_Strict):
    id: str
    label: str
    short: str


class FilterDef(_Strict):
    id: str
    label: str
    group: str
    topics: list[str] = Field(min_length=1)


class ItemType(_Strict):
    id: str
    label: str
    patterns: list[str] = Field(min_length=1)
    chip: bool = False

    @field_validator("patterns")
    @classmethod
    def _valid_patterns(cls, value: list[str]) -> list[str]:
        return _check_regexes(value)


class Topic(_Strict):
    id: str
    label: str
    weight: int
    patterns: list[str] = Field(min_length=1)
    exclude: list[str] = Field(default_factory=list)
    classes: list[str] = Field(default_factory=list)
    tech: bool = False

    @field_validator("patterns", "exclude")
    @classmethod
    def _valid_patterns(cls, value: list[str]) -> list[str]:
        return _check_regexes(value)


class TopicsConfig(_Strict):
    min_score: int = Field(ge=0)
    class_min_score: int = Field(default=1, ge=0)
    classes: list[DeviceClass] = Field(min_length=1)
    types: list[ItemType] = Field(default_factory=list)
    filters: list[FilterDef] = Field(default_factory=list)
    topics: list[Topic]

    @model_validator(mode="after")
    def _references(self) -> TopicsConfig:
        class_ids = [c.id for c in self.classes]
        topic_ids = [t.id for t in self.topics]
        for name, ids in (
            ("class", class_ids),
            ("type", [t.id for t in self.types]),
            ("topic", topic_ids),
            ("filter", [f.id for f in self.filters]),
        ):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            if dupes:
                raise ValueError(f"duplicate {name} ids: {', '.join(dupes)}")
        for topic in self.topics:
            unknown = [c for c in topic.classes if c not in class_ids]
            if unknown:
                raise ValueError(f"topic {topic.id!r} uses unknown classes: {', '.join(unknown)}")
        for flt in self.filters:
            unknown = [t for t in flt.topics if t not in topic_ids]
            if unknown:
                raise ValueError(f"filter {flt.id!r} uses unknown topics: {', '.join(unknown)}")
        return self


class WatchEntry(_Strict):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: str
    match: list[str] = Field(min_length=1)
    require: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    device_class: str | None = Field(default=None, alias="class")
    note: str = ""


class WatchlistConfig(_Strict):
    watchlist: list[WatchEntry] = Field(default_factory=list)


class Config(BaseModel):
    sources: SourcesConfig
    topics: TopicsConfig
    watchlist: WatchlistConfig

    @model_validator(mode="after")
    def _watch_classes(self) -> Config:
        class_ids = {c.id for c in self.topics.classes}
        for entry in self.watchlist.watchlist:
            if entry.device_class and entry.device_class not in class_ids:
                raise ValueError(
                    f"watchlist entry {entry.name!r} uses unknown class {entry.device_class!r}"
                )
        return self

    def min_score_for(self, source_id: str) -> int:
        for source in self.sources.sources:
            if source.id == source_id and source.min_score is not None:
                return source.min_score
        return self.topics.min_score


def _load[T: BaseModel](path: Path, model: type[T]) -> T:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise ConfigError(f"{path}: file is missing") from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        raise ConfigError(f"{path}: not valid YAML{where}: {exc}") from exc
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        lines = [
            f"{path}: {'.'.join(str(p) for p in err['loc']) or '(root)'}: "
            f"{err['msg'].removeprefix('Value error, ')}"
            for err in exc.errors()
        ]
        raise ConfigError("\n".join(lines)) from exc


def load_config(config_dir: Path) -> Config:
    try:
        return Config(
            sources=_load(config_dir / "sources.yaml", SourcesConfig),
            topics=_load(config_dir / "topics.yaml", TopicsConfig),
            watchlist=_load(config_dir / "watchlist.yaml", WatchlistConfig),
        )
    except ValidationError as exc:
        raise ConfigError(
            "\n".join(
                f"{config_dir}: {err['msg'].removeprefix('Value error, ')}" for err in exc.errors()
            )
        ) from exc
