from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .domains import DomainCatalog
from .errors import HarnessValidationError, ValidationIssue
from .models import PreparedRun, TaskManifest
from .tasks import resolved_deliverables, validate_task

_RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _run_id() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{timestamp}-{uuid.uuid4().hex[:8]}"


class RunPreparer:
    """Prepare an isolated, reproducible workspace without running an agent."""

    def __init__(self, catalog: DomainCatalog):
        self.catalog = catalog

    def prepare(
        self,
        task: TaskManifest,
        *,
        output_root: str | Path = "runs",
        run_id: str | None = None,
    ) -> PreparedRun:
        domain = validate_task(task, self.catalog)
        resolved_id = run_id or _run_id()
        if not _RUN_ID_PATTERN.fullmatch(resolved_id):
            raise HarnessValidationError(
                [ValidationIssue("invalid_run_id", "run id must be a single safe path segment")]
            )

        run_dir = Path(output_root).expanduser().resolve() / task.id / resolved_id
        if run_dir.exists():
            raise HarnessValidationError(
                [ValidationIssue("run_exists", "run directory already exists", run_dir)]
            )
        workspace = run_dir / "workspace"
        inputs_dir = workspace / "inputs"
        outputs_dir = workspace / "outputs"
        inputs_dir.mkdir(parents=True)
        outputs_dir.mkdir()

        try:
            for artifact in task.inputs:
                source = task.task_root.joinpath(*artifact.path.parts)
                if not source.exists():
                    continue
                destination = workspace.joinpath(*artifact.path.parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                if artifact.kind == "directory":
                    shutil.copytree(source, destination, dirs_exist_ok=True)
                else:
                    shutil.copy2(source, destination)

            manifest = {
                "schema_version": 1,
                "run_id": resolved_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "status": "prepared",
                "task": {
                    "id": task.id,
                    "domain": task.domain,
                    "objective": task.objective,
                    "source": str(task.source),
                    "constraints": list(task.constraints),
                },
                "domain": {
                    "id": domain.id,
                    "name": domain.name,
                    "source": str(domain.source),
                    "allowed_tools": list(domain.allowed_tools),
                },
                "inputs": [item.to_dict() for item in task.inputs],
                "deliverables": [
                    item.to_dict() for item in resolved_deliverables(task, domain)
                ],
                "evaluation": [item.to_dict() for item in task.evaluation],
                "paths": {
                    "workspace": str(workspace),
                    "inputs": str(inputs_dir),
                    "outputs": str(outputs_dir),
                    "events": str(run_dir / "events.jsonl"),
                },
            }
            manifest_path = run_dir / "run.json"
            with manifest_path.open("w", encoding="utf-8") as handle:
                json.dump(manifest, handle, indent=2, sort_keys=True)
                handle.write("\n")
        except Exception:
            shutil.rmtree(run_dir, ignore_errors=True)
            raise

        return PreparedRun(
            id=resolved_id,
            run_dir=run_dir,
            workspace=workspace,
            manifest_path=manifest_path,
            task=task,
            domain=domain,
        )
