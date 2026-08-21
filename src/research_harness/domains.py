from __future__ import annotations

import json
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from .errors import HarnessValidationError, ValidationIssue
from .models import DomainPack


def _read_json(path: Path, *, kind: str) -> Mapping[str, object]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise HarnessValidationError(
            [ValidationIssue("missing_manifest", f"{kind} manifest does not exist", path)]
        ) from exc
    except json.JSONDecodeError as exc:
        raise HarnessValidationError(
            [
                ValidationIssue(
                    "invalid_json",
                    f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",
                    path,
                )
            ]
        ) from exc
    except OSError as exc:
        raise HarnessValidationError(
            [ValidationIssue("unreadable_manifest", f"cannot read {kind} manifest: {exc}", path)]
        ) from exc
    if not isinstance(data, Mapping):
        raise HarnessValidationError(
            [ValidationIssue("invalid_type", f"{kind} manifest must be a JSON object", path)]
        )
    return data


def load_domain_pack(path: str | Path) -> DomainPack:
    manifest_path = Path(path).expanduser().resolve()
    return DomainPack.from_dict(_read_json(manifest_path, kind="domain"), source=manifest_path)


class DomainCatalog:
    """Immutable collection of domain packs keyed by stable domain id."""

    def __init__(self, domains: Iterable[DomainPack] = ()):
        by_id: dict[str, DomainPack] = {}
        for domain in domains:
            if domain.id in by_id:
                first = by_id[domain.id].source
                raise HarnessValidationError(
                    [
                        ValidationIssue(
                            "duplicate_domain",
                            f"domain '{domain.id}' is declared more than once; "
                            f"first seen at {first}",
                            domain.source,
                        )
                    ]
                )
            by_id[domain.id] = domain
        self._by_id = by_id

    @classmethod
    def discover(cls, roots: Iterable[str | Path]) -> DomainCatalog:
        manifests: list[Path] = []
        for raw_root in roots:
            root = Path(raw_root).expanduser().resolve()
            if root.is_file():
                manifests.append(root)
                continue
            if not root.exists():
                raise HarnessValidationError(
                    [ValidationIssue("missing_domain_root", "domain root does not exist", root)]
                )
            direct = root / "domain.json"
            if direct.is_file():
                manifests.append(direct)
            manifests.extend(path for path in root.glob("*/domain.json") if path.is_file())
        return cls(load_domain_pack(path) for path in sorted(set(manifests)))

    def require(self, domain_id: str) -> DomainPack:
        try:
            return self._by_id[domain_id]
        except KeyError as exc:
            available = ", ".join(sorted(self._by_id)) or "none"
            raise HarnessValidationError(
                [
                    ValidationIssue(
                        "unknown_domain",
                        f"domain '{domain_id}' is not installed; available domains: {available}",
                    )
                ]
            ) from exc

    def __iter__(self) -> Iterator[DomainPack]:
        return iter(sorted(self._by_id.values(), key=lambda item: item.id))

    def __len__(self) -> int:
        return len(self._by_id)
