# Architecture

## Principle

The harness core coordinates research work but does not contain domain knowledge. A domain is
an installed capability package, not a free-form label. A task refers to a domain by stable id,
and a prepared run snapshots the resolved task/domain contract before any agent executes.

The handwritten long-running-task sketch and its refined architecture are documented in
[long-running-harness-architecture.md](long-running-harness-architecture.md). Its central
clarification is that the run controller surrounds the agent runtime: the agent chooses research
actions, while the controller owns lifecycle, budgets, checkpoints, cancellation, and events.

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

## Refined component boundaries

- **Run Controller** owns lifecycle, budgets, cancellation, checkpoints, and append-only events.
- **Agent Runtime** owns the bounded model/tool loop and context compaction.
- **Model Router** normalizes model providers, usage, tool calls, streaming, and errors.
- **Capability Registry** resolves tools, skills, MCP capabilities, evaluators, and external
  agents with authorization checks.
- **Execution Environments** provide trusted-local, container, remote, GPU, or domain-specific
  runtimes.
- **Workspace and Artifact Inventory** separate stored bytes from provenance and validation.
- **Completion Gate** verifies declared deliverables before a run becomes successful.
- **Evaluator Engine** scores completed artifacts independently from the agent loop.
- **Workflow Plugins** coordinate specialized research processes without creating a second agent
  runtime.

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
