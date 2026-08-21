from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class ValidationIssue:
    """A stable, machine-readable validation failure."""

    code: str
    message: str
    path: Path | None = None

    def __str__(self) -> str:
        location = f" ({self.path})" if self.path is not None else ""
        return f"[{self.code}] {self.message}{location}"


class HarnessValidationError(ValueError):
    """Raised when a domain, task, or run contract is invalid."""

    def __init__(self, issues: Iterable[ValidationIssue]):
        self.issues = tuple(issues)
        if not self.issues:
            raise ValueError("HarnessValidationError requires at least one issue")
        super().__init__("\n".join(str(issue) for issue in self.issues))
