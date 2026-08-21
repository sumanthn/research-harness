from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_harness.domains import DomainCatalog
from research_harness.errors import HarnessValidationError
from research_harness.models import safe_relative_path
from research_harness.tasks import load_task_manifest, resolved_deliverables, validate_task


REPO_ROOT = Path(__file__).resolve().parents[1]


class TaskContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = DomainCatalog.discover([REPO_ROOT / "domains"])

    def test_example_task_is_valid_and_merges_domain_deliverable(self) -> None:
        task = load_task_manifest(REPO_ROOT / "examples/tasks/literature-scan/task.json")
        domain = validate_task(task, self.catalog)
        paths = [item.path.as_posix() for item in resolved_deliverables(task, domain)]
        self.assertEqual(paths, ["outputs/report.md", "outputs/source-map.json"])

    def test_rejects_path_traversal(self) -> None:
        with self.assertRaisesRegex(HarnessValidationError, "unsafe_path"):
            safe_relative_path("../secret", field_name="input.path")

    def test_rejects_wrong_artifact_namespace(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "task.json"
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id": "wrong-namespace",
                        "domain": "general-research",
                        "objective": "Test namespace validation.",
                        "inputs": [{"path": "data.csv", "description": "Outside inputs."}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(HarnessValidationError, "invalid_artifact_namespace"):
                load_task_manifest(path)

    def test_reports_all_missing_required_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = {
                "schema_version": 1,
                "id": "missing-inputs",
                "domain": "general-research",
                "objective": "Test validation.",
                "inputs": [
                    {"path": "inputs/one.txt", "description": "One"},
                    {"path": "inputs/two.txt", "description": "Two"},
                ],
            }
            path = root / "task.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            task = load_task_manifest(path)
            with self.assertRaises(HarnessValidationError) as raised:
                validate_task(task, self.catalog)
            self.assertEqual(
                [issue.code for issue in raised.exception.issues],
                ["missing_input", "missing_input"],
            )

    def test_rejects_input_symlink_that_escapes_task_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            task_root = root / "task"
            task_root.mkdir()
            external = root / "external.txt"
            external.write_text("secret", encoding="utf-8")
            task_root.joinpath("inputs").mkdir()
            task_root.joinpath("inputs/linked.txt").symlink_to(external)
            manifest = {
                "schema_version": 1,
                "id": "escaped-input",
                "domain": "general-research",
                "objective": "Test resolved input containment.",
                "inputs": [
                    {"path": "inputs/linked.txt", "description": "Escaped symlink"}
                ],
            }
            path = task_root / "task.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(HarnessValidationError, "unsafe_input"):
                validate_task(load_task_manifest(path), self.catalog)

    def test_rejects_evaluator_not_declared_by_domain(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = {
                "schema_version": 1,
                "id": "bad-evaluator",
                "domain": "general-research",
                "objective": "Test evaluator resolution.",
                "evaluation": [
                    {
                        "id": "custom-check",
                        "description": "A missing evaluator.",
                        "evaluator": "not-installed",
                    }
                ],
            }
            path = root / "task.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(HarnessValidationError, "unsupported_evaluator"):
                validate_task(load_task_manifest(path), self.catalog)


if __name__ == "__main__":
    unittest.main()
