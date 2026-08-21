# Architecture

## Principle

The harness core coordinates research work but does not contain domain knowledge. A domain is
an installed capability package, not a free-form label. A task refers to a domain by stable id,
and a prepared run snapshots the resolved task/domain contract before any agent executes.

```text
task.json ──resolve──> domain.json
    │                     │
    └────────┬────────────┘
             v
      validated contract
             │
             v
     isolated run workspace
             │
      ┌──────┴──────┐
      v             v
  agent runtime   evaluator runtime
      │             │
      └──────┬──────┘
             v
       artifacts + events
```

## Current boundaries

- `models.py` owns versioned, serializable contracts. It contains no provider or UI code.
- `domains.py` discovers domain packs and rejects duplicate ids.
- `tasks.py` resolves a task against an installed domain and checks inputs/evaluators.
- `runs.py` creates isolated workspaces and writes the immutable starting run manifest.
- The CLI is a thin adapter over these APIs.

Input and deliverable paths are always relative. Inputs must live below `inputs/`, deliverables
below `outputs/`, and absolute paths, `..` traversal, or symlink escapes are rejected before
filesystem operations. Prepared runs copy only declared task inputs into `workspace/inputs` and
reserve `workspace/outputs` for generated artifacts.

## Domain pack contract

A `domain.json` currently declares:

- identity and schema version;
- the domain prompt block;
- stable tool capability ids;
- required deliverables;
- evaluator ids the domain supports;
- open-ended metadata.

Tool and evaluator ids are declarative in this first slice. The next layer will resolve them
through registries, keeping provider implementations out of domain manifests.

## Task contract

A `task.json` declares its objective, file or directory inputs, constraints, additional
deliverables, evaluation criteria, and metadata. Domain-required deliverables are defaults; a
task may override a default at the same path or add more artifacts.

## Planned layers

1. Event protocol and resumable run state (`prepared`, `running`, terminal states).
2. Tool and evaluator registries with explicit capability checks.
3. A provider-neutral single-agent runtime with bounded rounds, time, and token budgets.
4. Artifact validation and evaluator execution separated from agent execution.
5. Optional memory, delegation, sandbox, API, and UI layers built around the same run contract.

The initial runtime should remain single-agent and inspectable. Delegation and workflow graphs
can be added after traces and evaluator contracts are stable.
