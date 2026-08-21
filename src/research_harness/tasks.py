from __future__ import annotations

from pathlib import Path

from .domains import DomainCatalog, _read_json
from .errors import HarnessValidationError, ValidationIssue
from .models import ArtifactSpec, DomainPack, TaskManifest


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def load_task_manifest(path: str | Path) -> TaskManifest:
    manifest_path = Path(path).expanduser().resolve()
    return TaskManifest.from_dict(_read_json(manifest_path, kind="task"), source=manifest_path)


def resolved_deliverables(task: TaskManifest, domain: DomainPack) -> tuple[ArtifactSpec, ...]:
    """Merge defaults with task overrides while retaining deterministic order."""

    by_path = {item.path: item for item in domain.required_deliverables}
    by_path.update({item.path: item for item in task.deliverables})
    return tuple(by_path[path] for path in sorted(by_path, key=lambda item: item.as_posix()))


def validate_task(task: TaskManifest, catalog: DomainCatalog) -> DomainPack:
    domain = catalog.require(task.domain)
    issues: list[ValidationIssue] = []
    if task.source is None:
        issues.append(
            ValidationIssue(
                "missing_source", "task must be loaded from a manifest before validation"
            )
        )
    else:
        for artifact in task.inputs:
            candidate = task.task_root.joinpath(*artifact.path.parts)
            if not _is_within(candidate, task.task_root):
                issues.append(
                    ValidationIssue(
                        "unsafe_input",
                        f"input '{artifact.path.as_posix()}' resolves outside the task directory",
                        candidate,
                    )
                )
                continue
            if not candidate.exists():
                if not artifact.required:
                    continue
                issues.append(
                    ValidationIssue(
                        "missing_input",
                        f"required input '{artifact.path.as_posix()}' does not exist",
                        candidate,
                    )
                )
                continue
            expected_kind_matches = (
                candidate.is_file() if artifact.kind == "file" else candidate.is_dir()
            )
            if not expected_kind_matches:
                issues.append(
                    ValidationIssue(
                        "input_kind_mismatch",
                        f"input '{artifact.path.as_posix()}' must be a {artifact.kind}",
                        candidate,
                    )
                )
                continue
            if artifact.kind == "directory":
                escaped_member = next(
                    (
                        member
                        for member in candidate.rglob("*")
                        if not _is_within(member, task.task_root)
                    ),
                    None,
                )
                if escaped_member is not None:
                    issues.append(
                        ValidationIssue(
                            "unsafe_input",
                            f"input directory '{artifact.path.as_posix()}' contains a path that "
                            "resolves outside the task directory",
                            escaped_member,
                        )
                    )

    installed_evaluators = set(domain.evaluator_ids)
    for criterion in task.evaluation:
        if criterion.evaluator not in installed_evaluators:
            issues.append(
                ValidationIssue(
                    "unsupported_evaluator",
                    f"criterion '{criterion.id}' requires evaluator '{criterion.evaluator}', "
                    f"which domain '{domain.id}' does not declare",
                    task.source,
                )
            )

    if not resolved_deliverables(task, domain):
        issues.append(
            ValidationIssue(
                "missing_deliverable_contract",
                "the task and its domain must declare at least one deliverable",
                task.source,
            )
        )
    if issues:
        raise HarnessValidationError(issues)
    return domain
