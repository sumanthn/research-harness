from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

from .errors import HarnessValidationError, ValidationIssue

SCHEMA_VERSION = 1
_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")


def require_identifier(value: Any, *, field_name: str) -> str:
    identifier = str(value or "").strip()
    if not _ID_PATTERN.fullmatch(identifier):
        raise HarnessValidationError(
            [
                ValidationIssue(
                    "invalid_identifier",
                    f"{field_name} must be a lowercase identifier containing letters, "
                    "numbers, '.', '_' or '-'",
                )
            ]
        )
    return identifier


def require_text(value: Any, *, field_name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise HarnessValidationError(
            [ValidationIssue("missing_field", f"{field_name} must be a non-empty string")]
        )
    return text


def safe_relative_path(value: Any, *, field_name: str) -> PurePosixPath:
    raw = str(value or "").strip().replace("\\", "/")
    path = PurePosixPath(raw)
    if not raw or path.is_absolute() or ".." in path.parts or path == PurePosixPath("."):
        raise HarnessValidationError(
            [
                ValidationIssue(
                    "unsafe_path",
                    f"{field_name} must be a non-empty relative path without '..'",
                )
            ]
        )
    return path


def _string_tuple(value: Any, *, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{field_name} must be an array")]
        )
    result: list[str] = []
    for index, item in enumerate(value):
        result.append(require_text(item, field_name=f"{field_name}[{index}]"))
    return tuple(result)


def _identifier_tuple(value: Any, *, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{field_name} must be an array")]
        )
    return tuple(
        require_identifier(item, field_name=f"{field_name}[{index}]")
        for index, item in enumerate(value)
    )


def _boolean(value: Any, *, field_name: str, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{field_name} must be a boolean")]
        )
    return value


@dataclass(frozen=True)
class ArtifactSpec:
    path: PurePosixPath
    description: str
    kind: str = "file"
    required: bool = True

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, field_name: str) -> ArtifactSpec:
        if not isinstance(data, Mapping):
            raise HarnessValidationError(
                [ValidationIssue("invalid_type", f"{field_name} must be an object")]
            )
        kind = str(data.get("kind", "file")).strip()
        if kind not in {"file", "directory"}:
            raise HarnessValidationError(
                [
                    ValidationIssue(
                        "invalid_artifact_kind",
                        f"{field_name}.kind must be 'file' or 'directory'",
                    )
                ]
            )
        return cls(
            path=safe_relative_path(data.get("path"), field_name=f"{field_name}.path"),
            description=require_text(
                data.get("description"), field_name=f"{field_name}.description"
            ),
            kind=kind,
            required=_boolean(
                data.get("required"), field_name=f"{field_name}.required", default=True
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path.as_posix(),
            "description": self.description,
            "kind": self.kind,
            "required": self.required,
        }


@dataclass(frozen=True)
class EvaluationCriterion:
    id: str
    description: str
    evaluator: str
    weight: float = 1.0

    @classmethod
    def from_dict(
        cls, data: Mapping[str, Any], *, field_name: str
    ) -> EvaluationCriterion:
        if not isinstance(data, Mapping):
            raise HarnessValidationError(
                [ValidationIssue("invalid_type", f"{field_name} must be an object")]
            )
        try:
            weight = float(data.get("weight", 1.0))
        except (TypeError, ValueError) as exc:
            raise HarnessValidationError(
                [ValidationIssue("invalid_weight", f"{field_name}.weight must be numeric")]
            ) from exc
        if weight <= 0:
            raise HarnessValidationError(
                [
                    ValidationIssue(
                        "invalid_weight", f"{field_name}.weight must be greater than zero"
                    )
                ]
            )
        return cls(
            id=require_identifier(data.get("id"), field_name=f"{field_name}.id"),
            description=require_text(
                data.get("description"), field_name=f"{field_name}.description"
            ),
            evaluator=require_identifier(
                data.get("evaluator"), field_name=f"{field_name}.evaluator"
            ),
            weight=weight,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "evaluator": self.evaluator,
            "weight": self.weight,
        }


def _artifact_tuple(
    value: Any, *, field_name: str, namespace: str
) -> tuple[ArtifactSpec, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{field_name} must be an array")]
        )
    artifacts = tuple(
        ArtifactSpec.from_dict(item, field_name=f"{field_name}[{index}]")
        for index, item in enumerate(value)
    )
    paths = [item.path for item in artifacts]
    if len(paths) != len(set(paths)):
        raise HarnessValidationError(
            [ValidationIssue("duplicate_artifact", f"{field_name} contains duplicate paths")]
        )
    outside_namespace = [
        item.path.as_posix() for item in artifacts if item.path.parts[0] != namespace
    ]
    if outside_namespace:
        raise HarnessValidationError(
            [
                ValidationIssue(
                    "invalid_artifact_namespace",
                    f"{field_name} paths must be under '{namespace}/': {outside_namespace}",
                )
            ]
        )
    return artifacts


def _evaluation_tuple(value: Any, *, field_name: str) -> tuple[EvaluationCriterion, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{field_name} must be an array")]
        )
    criteria = tuple(
        EvaluationCriterion.from_dict(item, field_name=f"{field_name}[{index}]")
        for index, item in enumerate(value)
    )
    ids = [item.id for item in criteria]
    if len(ids) != len(set(ids)):
        raise HarnessValidationError(
            [ValidationIssue("duplicate_criterion", f"{field_name} contains duplicate ids")]
        )
    return criteria


def _metadata(value: Any, *, field_name: str) -> Mapping[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{field_name} must be an object")]
        )
    return dict(value)


def _schema_version(value: Any, *, field_name: str) -> int:
    if isinstance(value, bool):
        value = -1
    try:
        version = int(value)
    except (TypeError, ValueError) as exc:
        raise HarnessValidationError(
            [ValidationIssue("invalid_schema_version", f"{field_name} must be an integer")]
        ) from exc
    if version != SCHEMA_VERSION:
        raise HarnessValidationError(
            [
                ValidationIssue(
                    "unsupported_schema_version",
                    f"{field_name}={version} is unsupported; expected {SCHEMA_VERSION}",
                )
            ]
        )
    return version


@dataclass(frozen=True)
class DomainPack:
    schema_version: int
    id: str
    name: str
    description: str
    system_prompt: str
    allowed_tools: tuple[str, ...] = ()
    required_deliverables: tuple[ArtifactSpec, ...] = ()
    evaluator_ids: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
    source: Path | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, source: Path | None = None) -> DomainPack:
        if not isinstance(data, Mapping):
            raise HarnessValidationError(
                [ValidationIssue("invalid_type", "domain manifest must be an object", source)]
            )
        return cls(
            schema_version=_schema_version(
                data.get("schema_version"), field_name="schema_version"
            ),
            id=require_identifier(data.get("id"), field_name="id"),
            name=require_text(data.get("name"), field_name="name"),
            description=require_text(data.get("description"), field_name="description"),
            system_prompt=require_text(data.get("system_prompt"), field_name="system_prompt"),
            allowed_tools=_string_tuple(data.get("allowed_tools"), field_name="allowed_tools"),
            required_deliverables=_artifact_tuple(
                data.get("required_deliverables"),
                field_name="required_deliverables",
                namespace="outputs",
            ),
            evaluator_ids=_identifier_tuple(
                data.get("evaluator_ids"), field_name="evaluator_ids"
            ),
            metadata=_metadata(data.get("metadata"), field_name="metadata"),
            source=source,
        )


@dataclass(frozen=True)
class TaskManifest:
    schema_version: int
    id: str
    domain: str
    objective: str
    background: str = ""
    constraints: tuple[str, ...] = ()
    inputs: tuple[ArtifactSpec, ...] = ()
    deliverables: tuple[ArtifactSpec, ...] = ()
    evaluation: tuple[EvaluationCriterion, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
    source: Path | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, source: Path | None = None) -> TaskManifest:
        if not isinstance(data, Mapping):
            raise HarnessValidationError(
                [ValidationIssue("invalid_type", "task manifest must be an object", source)]
            )
        return cls(
            schema_version=_schema_version(
                data.get("schema_version"), field_name="schema_version"
            ),
            id=require_identifier(data.get("id"), field_name="id"),
            domain=require_identifier(data.get("domain"), field_name="domain"),
            objective=require_text(data.get("objective"), field_name="objective"),
            background=str(data.get("background") or "").strip(),
            constraints=_string_tuple(data.get("constraints"), field_name="constraints"),
            inputs=_artifact_tuple(
                data.get("inputs"), field_name="inputs", namespace="inputs"
            ),
            deliverables=_artifact_tuple(
                data.get("deliverables"), field_name="deliverables", namespace="outputs"
            ),
            evaluation=_evaluation_tuple(data.get("evaluation"), field_name="evaluation"),
            metadata=_metadata(data.get("metadata"), field_name="metadata"),
            source=source,
        )

    @property
    def task_root(self) -> Path:
        if self.source is None:
            raise ValueError("task manifest has no source path")
        return self.source.parent


@dataclass(frozen=True)
class PreparedRun:
    id: str
    run_dir: Path
    workspace: Path
    manifest_path: Path
    task: TaskManifest
    domain: DomainPack
