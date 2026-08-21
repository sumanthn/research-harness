# Research Harness Build Plan

## 1. What a research harness is

A research harness is the infrastructure around a research agent. The model may decide what to
do next, but the harness controls what the model can access, how work is executed, what gets
recorded, when a run is complete, and how its result is evaluated.

A useful harness answers seven questions:

1. **What is the task?** A portable, validated task manifest.
2. **What kind of research is this?** A domain pack containing domain-specific instructions,
   capabilities, deliverables, and evaluators.
3. **What can the agent do?** A controlled registry of tools.
4. **How does the agent run?** A bounded model-and-tool execution loop.
5. **What happened?** An append-only event trace and reproducible run metadata.
6. **Did the run finish correctly?** Artifact-based completion checks.
7. **How good was the result?** Independent, repeatable evaluators.

The core should remain independent of chemistry, literature review, software engineering, or any
other domain. Domain behavior should enter through explicit packs instead of conditional logic in
the execution loop.

## 2. Target architecture

```text
                          ┌────────────────────┐
                          │     task.json      │
                          └─────────┬──────────┘
                                    │ resolve
                          ┌─────────v──────────┐
                          │    domain.json     │
                          └─────────┬──────────┘
                                    │ validate
                          ┌─────────v──────────┐
                          │   Run Controller   │
                          │ budgets + state    │
                          └────┬──────────┬────┘
                               │          │
                    ┌──────────v───┐  ┌───v──────────────┐
                    │ Agent Runtime │  │ Event/Artifact   │
                    │ model + tools │  │ Store            │
                    └──────────┬────┘  └───┬──────────────┘
                               │           │
                               └─────┬─────┘
                                     │ terminal candidate
                            ┌────────v────────┐
                            │ Completion Gate │
                            └────────┬────────┘
                                     │
                            ┌────────v────────┐
                            │ Evaluator Engine│
                            └─────────────────┘
```

### Dependency direction

```text
CLI / API / UI
      │
      v
application services
      │
      v
harness core  <── domain packs
      │
      ├── model adapters
      ├── tool adapters
      └── evaluator adapters
```

The core must never import an API, UI, benchmark, or particular domain. Outer layers may import
the core.

## 3. Contracts to stabilize first

Before building a sophisticated agent, define the contracts that make runs comparable.

### Task contract

A task should declare:

- stable task and domain ids;
- objective, background, and constraints;
- file or directory inputs;
- required deliverables;
- evaluation criteria and weights;
- optional metadata such as dataset version and benchmark split.

### Domain-pack contract

A domain pack should declare:

- stable id and schema version;
- domain prompt blocks;
- allowed capability ids;
- default deliverables;
- supported evaluator ids;
- optional workflow policy and resource requirements.

### Tool contract

Every tool should expose:

- a stable name and JSON-compatible input schema;
- read-only or mutating classification;
- timeout and cancellation behavior;
- required capabilities;
- a structured result envelope containing content, artifacts, error details, and timing.

### Model contract

Model adapters should normalize:

- messages and multimodal content;
- tool definitions and tool calls;
- streaming events;
- token usage and finish reasons;
- retryable versus terminal provider errors.

### Event contract

Every meaningful transition should become an append-only event:

- run created, started, paused, resumed, cancelled, or completed;
- model request and response;
- tool requested, started, succeeded, or failed;
- artifact created or updated;
- context compacted;
- completion accepted or rejected;
- evaluator started and scored.

Large or sensitive payloads should be stored as artifacts and referenced from events rather than
duplicated into the event stream.

## 4. Phased implementation plan

### Phase 0 — Domain and task foundation

Status: **implemented in the initial scaffold**.

Deliverables:

- versioned `domain.json` and `task.json` contracts;
- domain discovery and duplicate detection;
- task/input/evaluator validation;
- safe file and directory artifact paths;
- isolated run workspace preparation;
- reproducible starting `run.json`;
- CLI commands for domain listing, task validation, and run preparation.

Exit gate:

- tasks from at least two structurally different domains validate without adding domain-specific
  conditions to the core.

### Phase 1 — Run lifecycle and event protocol

Build a small run state machine before connecting an LLM.

States:

```text
prepared -> running -> completed
                    -> failed
                    -> cancelled
                    -> timed_out
```

Deliverables:

- `RunStatus` enum and validated state transitions;
- append-only `events.jsonl` writer;
- monotonically increasing event sequence numbers;
- atomic `run.json` status updates;
- cancellation token and deadline representation;
- replay code that reconstructs current run state from events;
- tests for invalid transitions, partial writes, and replay.

Exit gate:

- a simulated run can be started, traced, interrupted, replayed, and terminated without a model.

### Phase 2 — Capability, tool, and evaluator registries

Convert the declarative ids in domain packs into executable capabilities.

Deliverables:

- `Tool` and `Evaluator` protocols;
- registries with duplicate-id rejection;
- capability resolution before a run starts;
- structured tool result and evaluator result envelopes;
- read-only versus mutating tool metadata;
- built-in `files.read`, `files.write`, `artifact-exists`, and deterministic text evaluators;
- tests proving that an undeclared or unavailable capability cannot execute.

Exit gate:

- all tools and evaluators required by a task are resolved before the run enters `running`.

### Phase 3 — Provider-neutral single-agent runtime

Start with one inspectable loop. Do not introduce workflow graphs or subagents yet. Adapt and
modularize the proven `MultiTurnReactAgent` behavior from the sibling ResearchHarness project
rather than creating an unrelated ReAct loop from scratch.

Loop:

```text
compose context
    -> call model
    -> record response
    -> execute approved tool calls
    -> append results
    -> check budgets and completion
    -> repeat or terminate
```

Deliverables:

- `ModelAdapter` protocol;
- normalized assistant messages and tool calls;
- fake deterministic model for tests;
- one OpenAI-compatible adapter as the first real provider;
- extracted budget, retry, context-compaction, and tool-batching behavior from ResearchHarness;
- separation of the existing monolithic loop into model, tool executor, event, completion, and
  run-controller components;
- limits for rounds, runtime, input tokens, output tokens, and consecutive failures;
- provider retry policy with backoff and error classification;
- deterministic ordering for mutating calls;
- optional parallel execution only for independent read-only calls;
- clean cancellation and timeout propagation.

Exit gate:

- the fake model completes end-to-end tasks in tests, and one live provider can perform a small
  file-based research task while producing a complete event trace.

### Phase 4 — Completion and artifact validation

Plain assistant text should not automatically mean the research task is complete.

Deliverables:

- completion gate based on required artifacts;
- file-versus-directory checks;
- optional size, media type, and JSON-schema validation;
- rejection feedback returned to the agent when required work is missing;
- artifact inventory with hashes and provenance;
- terminal recovery when artifacts are complete but the final provider call fails.

Exit gate:

- a run cannot be marked `completed` while a required artifact is absent or invalid.

### Phase 5 — Independent evaluator engine

Evaluation must run outside the agent loop so it cannot silently change execution behavior.

Deliverables:

- weighted criterion execution;
- deterministic evaluators for artifacts, schemas, tests, and numeric metrics;
- optional model-judge evaluator with prompt/version capture;
- evaluator timeouts and failure states;
- raw scores, normalized scores, evidence, and aggregate score;
- `evaluation.json` plus evaluator events;
- ability to re-evaluate an existing run without rerunning the agent.

Exit gate:

- the same run can be evaluated twice with the same deterministic evaluator and produce the same
  score; evaluator version changes remain visible.

### Phase 6 — Domain-pack SDK

Make it easy to add a domain without editing core code.

Deliverables:

- domain-pack template and authoring guide;
- prompt files separate from the JSON manifest;
- Python entry points for optional tools and evaluators;
- pack-level validation command;
- compatibility checks for core and schema versions;
- fixtures for general research and scientific reproduction;
- tests that install a third domain externally and discover it at runtime.

Exit gate:

- a new domain can be installed and used without modifying `src/research_harness`.

### Phase 7 — Context management and resumability

Long research tasks require bounded context and recoverability.

Deliverables:

- token accounting per model call and whole run;
- recent-history retention policy;
- model-generated or deterministic compaction summaries;
- compaction events containing source ranges and summary version;
- checkpoints sufficient to resume after process restart;
- idempotency keys for tool calls that may be retried.

Exit gate:

- a long simulated run compacts context, restarts, resumes, and produces a trace that explains
  exactly what context the model saw.

### Phase 8 — Sandbox and security boundary

Local subprocess execution is useful but must not be confused with isolation.

Deliverables:

- abstract sandbox interface;
- local workspace provider for trusted development;
- container or remote sandbox provider for untrusted tasks;
- CPU, memory, process, disk, and network controls;
- explicit environment-variable allowlist;
- secret redaction in events and support bundles;
- path and symlink containment tests at every filesystem boundary.

Exit gate:

- untrusted execution cannot read host files outside the mounted workspace or inherit undeclared
  secrets.

### Phase 9 — Benchmark runner and comparison

Once execution and evaluation contracts are stable, add repeatable experiments.

Deliverables:

- task-suite manifests;
- repeated runs with seeds and model configuration snapshots;
- concurrency limits and provider-rate controls;
- aggregate success, score, cost, latency, and tool-use reports;
- comparison across models, prompts, domain-pack versions, and harness policies;
- exportable flat JSONL/JSON/CSV results.

Exit gate:

- two harness configurations can be compared on the same immutable task suite with attributable
  differences.

### Phase 10 — Optional product and advanced orchestration layers

Add these only after the single-agent runtime is reliable:

- OpenAI-compatible or native HTTP API;
- streaming web UI and run inspector;
- persistent database for multi-user operation;
- scheduled tasks;
- memory retrieval;
- subagent delegation;
- workflow graphs;
- remote tool protocols such as MCP.

Scientific discovery workflows inspired by InternAgent should enter through an explicit workflow
plugin boundary. They may coordinate specialized agent steps and experiment backends, but each
individual agent run must use the same core runtime, events, artifacts, and evaluators.

These features should consume the same task, run, event, artifact, and evaluator contracts. They
must not create a second execution path.

## 5. MVP definition

The first useful MVP ends after Phase 5. It should be able to:

1. discover a domain pack;
2. validate a task and its inputs;
3. prepare an isolated workspace;
4. run one bounded tool-using agent;
5. record every model and tool transition;
6. require valid output artifacts;
7. evaluate those artifacts independently;
8. replay and inspect the complete run.

The MVP does not need a web UI, subagents, long-term memory, a scheduler, or distributed
execution.

## 6. Testing strategy

Use four levels of tests:

| Level | Purpose | Examples |
| --- | --- | --- |
| Contract | Validate schemas and invariants | invalid ids, paths, states, capabilities |
| Component | Test one adapter or service | event writer, registry, completion gate |
| End-to-end offline | Exercise a full run with fakes | deterministic model and tools |
| Live opt-in | Verify external integrations | real provider, search API, remote sandbox |

Default CI must not require secrets or external APIs. Live tests must require an explicit opt-in.

Every phase should include:

- success-path tests;
- timeout and cancellation tests;
- malformed input tests;
- restart or partial-write tests where persistence is involved;
- security tests for filesystem, shell, network, or secret boundaries.

## 7. Operational rules

- Snapshot model, prompt, domain-pack, tool, evaluator, and task versions into each run.
- Treat events as append-only; corrections become new events.
- Keep generated artifacts separate from trace metadata.
- Never let evaluator prompts or reference answers leak into the agent context.
- Require explicit budgets before starting expensive or long-running work.
- Prefer deterministic checks before model judges.
- Keep benchmark-specific adapters outside the core.
- Optimize only after traces show where time, tokens, or failures occur.

## 8. Immediate next implementation slice

Implement Phase 1 in this order:

1. Add `RunStatus`, `EventType`, and `RunEvent` contracts.
2. Add an atomic JSONL event writer with sequence numbers.
3. Add a `RunStore` that owns `run.json` transitions.
4. Add start, cancel, fail, timeout, and complete CLI operations.
5. Add event replay and state-consistency checks.
6. Test interruption and invalid state transitions.

This creates the durable spine needed by every later model, tool, evaluator, API, and UI feature.
