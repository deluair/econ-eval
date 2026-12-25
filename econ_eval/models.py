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
        if not math.isfinite(self.score) or not (0.0 <= self.score <= 1.0):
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
        if not self.id or not self.id.strip():
            raise ValueError("task id must be non-empty")
        if self.track not in VALID_TRACKS:
            raise ValueError(f"{self.id}: unknown track {self.track!r}")
        gtype = self.grader.get("type")
        if gtype not in VALID_GRADERS:
            raise ValueError(f"{self.id}: unknown grader type {gtype!r}")
        if not self.source or not self.source.strip():
            raise ValueError(f"{self.id}: a source (provenance) is required")
        if self.samples < 1:
            raise ValueError(f"{self.id}: samples must be >= 1, got {self.samples!r}")

    @classmethod
    def from_yaml(cls, path: str | Path) -> Task:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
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
