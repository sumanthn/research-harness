# Multi-domain Research Harness

This repository is the beginning of a domain-neutral harness for research agents. The core
owns task validation, domain discovery, isolated run preparation, artifact contracts, and run
metadata. Domain-specific prompts, tools, deliverables, and evaluators live in **domain packs**
outside the core.

The first slice intentionally does not include an LLM loop. Establishing stable task, domain,
and run contracts first prevents chemistry, literature review, software research, or another
early use case from becoming the hidden architecture of the whole system.

## What works now

- Load and validate versioned `domain.json` packs.
- Load portable `task.json` manifests.
- Reject unsafe input and deliverable paths that escape a task or run workspace.
- Merge domain-required deliverables with task-specific deliverables.
- Validate domain availability and required task inputs.
- Prepare an isolated run workspace, copy declared inputs, and write a reproducible run manifest.
- Discover all checked-in domains through a small CLI.

## Quick start

The project has no runtime dependencies and requires Python 3.9 or newer.

```bash
PYTHONPATH=src python3 -m research_harness.cli domains
PYTHONPATH=src python3 -m research_harness.cli validate examples/tasks/literature-scan/task.json
PYTHONPATH=src python3 -m research_harness.cli prepare examples/tasks/literature-scan/task.json
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

For an editable command-line install:

```bash
python3 -m pip install -e .
research-harness domains
```

## Repository layout

```text
src/research_harness/   Domain-neutral Python package
domains/                Checked-in domain packs
examples/tasks/         Portable example tasks and their inputs
tests/                  Contract and run-preparation tests
docs/                   Architecture notes and reference-project findings
runs/                   Generated run workspaces (gitignored)
```

See [docs/build-plan.md](docs/build-plan.md) for the phased implementation plan,
[docs/architecture.md](docs/architecture.md) for the boundaries, and
[docs/reference-analysis.md](docs/reference-analysis.md) for the comparison with the three
projects in `../existing-projects`. The deeper execution-path review is in
[docs/existing-project-agent-analysis.md](docs/existing-project-agent-analysis.md), and the
handwritten long-running-task architecture is refined in
[docs/long-running-harness-architecture.md](docs/long-running-harness-architecture.md).
