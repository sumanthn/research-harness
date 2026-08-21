from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_harness.domains import DomainCatalog
from research_harness.errors import HarnessValidationError
from research_harness.runs import RunPreparer
from research_harness.tasks import load_task_manifest


REPO_ROOT = Path(__file__).resolve().parents[1]


class RunPreparerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = DomainCatalog.discover([REPO_ROOT / "domains"])
        self.task = load_task_manifest(REPO_ROOT / "examples/tasks/literature-scan/task.json")

    def test_prepares_isolated_workspace_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            prepared = RunPreparer(self.catalog).prepare(
                self.task, output_root=temporary, run_id="test-run"
            )
            copied = prepared.workspace / "inputs/brief.md"
            self.assertTrue(copied.is_file())
            self.assertTrue((prepared.workspace / "outputs").is_dir())
            manifest = json.loads(prepared.manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "prepared")
            self.assertEqual(manifest["domain"]["id"], "general-research")
            self.assertEqual(
                [item["path"] for item in manifest["deliverables"]],
                ["outputs/report.md", "outputs/source-map.json"],
            )

    def test_refuses_to_overwrite_existing_run(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            preparer = RunPreparer(self.catalog)
            preparer.prepare(self.task, output_root=temporary, run_id="same-run")
            with self.assertRaisesRegex(HarnessValidationError, "run_exists"):
                preparer.prepare(self.task, output_root=temporary, run_id="same-run")

    def test_copies_declared_input_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            task_root = root / "task"
            dataset = task_root / "inputs/dataset"
            dataset.mkdir(parents=True)
            dataset.joinpath("rows.csv").write_text("value\n1\n", encoding="utf-8")
            task_path = task_root / "task.json"
            task_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id": "directory-input",
                        "domain": "general-research",
                        "objective": "Test directory copying.",
                        "inputs": [
                            {
                                "path": "inputs/dataset",
                                "description": "Example dataset.",
                                "kind": "directory",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            task = load_task_manifest(task_path)
            prepared = RunPreparer(self.catalog).prepare(
                task, output_root=root / "runs", run_id="directory-run"
            )
            self.assertEqual(
                (prepared.workspace / "inputs/dataset/rows.csv").read_text(encoding="utf-8"),
                "value\n1\n",
            )


if __name__ == "__main__":
    unittest.main()
