# Reference-project analysis

The sibling `../existing-projects` directory contains three useful but differently positioned
systems. This repository takes concepts from them, not source code.

## ResearchHarness

Useful traits:

- a compact native tool-calling loop;
- an explicit workspace root;
- flat JSONL traces;
- benchmark adapters outside the generic agent base;
- completion hooks that can require an artifact such as `report/report.md`.

Limitation for this project: most variation is expressed through prompt files and subclasses.
That is effective for benchmarks, but it does not fully describe a domain's input, artifact,
tool, and evaluator capabilities as one portable contract.

## InternAgent

Useful traits:

- tasks carry a domain, goal, background, and constraints;
- scientific reproduction tasks package data, target papers, related work, checklists, code,
  outputs, reports, and scores;
- iterative experiment/evaluation cycles and task-scoped memory are first-class.

Limitation for this project: the scientific-discovery workflow is the architecture. Domain
fields flow through many agents and prompts, which makes it harder to reuse the substrate for a
domain with a different lifecycle.

## DeerFlow

Useful traits:

- a strict reusable-harness/application dependency boundary;
- isolated per-thread workspaces and sandbox providers;
- extension registries for tools, skills, middleware, and services;
- persistent lifecycle events, background work, compaction, and mature operational controls.

Limitation for this project: it is a full agent product and platform. Adopting its topology at
the start would obscure the small execution and evaluation contract this harness needs to make
comparable.

## Resulting decisions

| Concern | Initial decision |
| --- | --- |
| Core size | Dependency-light Python library, no UI or orchestration graph |
| Domain variation | Versioned domain packs discovered outside the core |
| Task portability | Versioned JSON manifest plus task-local declared inputs |
| Completion | Required artifact contracts, not plain assistant text alone |
| Evaluation | Named criteria resolved by evaluator ids, separate from execution |
| Isolation | One copied-input workspace per run |
| Observability | Run manifest now; append-only event protocol next |
| Advanced features | Memory, subagents, sandboxes, and serving remain outer layers |
