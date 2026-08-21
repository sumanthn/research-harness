"""Public contracts for the multi-domain research harness."""

from .domains import DomainCatalog, load_domain_pack
from .errors import HarnessValidationError, ValidationIssue
from .models import DomainPack, PreparedRun, TaskManifest
from .runs import RunPreparer
from .tasks import load_task_manifest, validate_task

__all__ = [
    "DomainCatalog",
    "DomainPack",
    "HarnessValidationError",
    "PreparedRun",
    "RunPreparer",
    "TaskManifest",
    "ValidationIssue",
    "load_domain_pack",
    "load_task_manifest",
    "validate_task",
]
