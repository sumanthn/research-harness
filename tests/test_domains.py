from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_harness.domains import DomainCatalog
from research_harness.errors import HarnessValidationError


REPO_ROOT = Path(__file__).resolve().parents[1]


class DomainCatalogTests(unittest.TestCase):
    def test_discovers_checked_in_domains(self) -> None:
        catalog = DomainCatalog.discover([REPO_ROOT / "domains"])
        self.assertEqual(
            [domain.id for domain in catalog],
            ["general-research", "scientific-reproduction"],
        )

    def test_rejects_duplicate_domain_ids(self) -> None:
        source = REPO_ROOT / "domains" / "general-research" / "domain.json"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("first", "second"):
                target = root / name
                target.mkdir()
                target.joinpath("domain.json").write_text(source.read_text(), encoding="utf-8")
            with self.assertRaisesRegex(HarnessValidationError, "duplicate_domain"):
                DomainCatalog.discover([root])

    def test_rejects_unknown_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "domain.json"
            path.write_text(json.dumps({"schema_version": 999}), encoding="utf-8")
            with self.assertRaisesRegex(HarnessValidationError, "unsupported_schema_version"):
                DomainCatalog.discover([path])


if __name__ == "__main__":
    unittest.main()
