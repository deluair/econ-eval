"""Core data models for the benchmark."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

VALID_TRACKS = {"quantitative", "reasoning", "coding", "writing", "finance", "review", "agent"}
VALID_GRADERS = {"numeric", "exact", "code_exec", "judge", "artifact"}


@dataclass
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    latency_s: float
    model: str
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Grade:
    score: float          # in [0, 1]
    passed: bool
    detail: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.score, bool) or not math.isfinite(self.score) or not (0.0 <= self.score <= 1.0):
            raise ValueError(f"Grade.score must be finite and in [0, 1], got {self.score!r}")


@dataclass
class Task:
    id: str
    track: str
    prompt: str
    grader: dict[str, Any]
    source: str
    samples: int = 5
    files: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("task id must be non-empty")
        if self.track not in VALID_TRACKS:
            raise ValueError(f"{self.id}: unknown track {self.track!r}")
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ValueError(f"{self.id}: prompt must be non-empty")
        if not isinstance(self.grader, dict):
            raise TypeError(f"{self.id}: grader must be a mapping")
        gtype = self.grader.get("type")
        if gtype not in VALID_GRADERS:
            raise ValueError(f"{self.id}: unknown grader type {gtype!r}")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError(f"{self.id}: a source (provenance) is required")
        if isinstance(self.samples, bool) or not isinstance(self.samples, int) or self.samples < 1:
            raise ValueError(f"{self.id}: samples must be an int >= 1, got {self.samples!r}")

    @classmethod
    def from_yaml(cls, path: str | Path) -> Task:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError(f"{path}: task YAML must be a mapping, got {type(data).__name__}")
        missing = [k for k in ("id", "track", "prompt", "grader", "source") if k not in data]
        if missing:
            raise ValueError(f"{path}: missing required task keys: {missing}")
        return cls(
            id=data["id"],
            track=data["track"],
            prompt=data["prompt"],
            grader=data["grader"],
            source=data["source"],
            samples=data.get("samples", 5),
            files=data.get("files"),
        )


@dataclass
class Sample:
    task_id: str
    model: str
    idx: int
    completion: Completion
