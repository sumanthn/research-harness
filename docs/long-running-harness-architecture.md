# Long-Running Research Harness Architecture

## Source sketch

This plan interprets the handwritten architecture in
`/Users/sumanth/Desktop/research-harness.jpg`.

The sketch presents a long-running task above a harness containing tools, skills, memory, MCP,
an agent, models, features, data, controls, and custom environments. Its central idea is sound:
the agent performs reasoning while the harness supplies capabilities, state, execution, and
operational control.

The approximate original topology is:

```text
Long-running task
        │
        v
┌──────────── Harness ─────────────┐
│                                  │
│  Tools    Skills    Memory   MCP │
│                 │                │
│              Agent              │
│             /     \              │
│       Features    Models         │
│           │                      │
│          Data                    │
│                                  │
│ Controls              Custom envs│
└──────────────────────────────────┘
```

## Architectural interpretation

### Long-running task

The top-level long-running task should become a **Run Controller**. It is separate from the
reasoning agent and owns:

- lifecycle state;
- runtime, round, token, and cost budgets;
- cancellation and deadlines;
- checkpoints and resume;
- retries and failure recovery;
- append-only run events;
- final completion and evaluation dispatch.

The agent decides the next research action. The controller decides whether and how that action is
allowed to run.

### Harness

The harness is the reusable execution substrate. It coordinates the run controller, agent
runtime, capability registry, workspaces, artifacts, memory, execution environments, completion
checks, and evaluators. It should not contain domain-specific research logic.

### Agent

The agent is a bounded model-and-tool loop responsible for:

- composing model context;
- requesting the next action from a model;
- translating normalized tool calls into capability requests;
- observing results;
- managing context compaction;
- proposing terminal completion.

The initial runtime should adapt the proven `MultiTurnReactAgent` behavior from the sibling
ResearchHarness project while separating the loop into smaller model, tool, event, completion,
and run-controller components.

### Tools, skills, and MCP

These belong to a unified **Capability Registry**:

```text
Capability Registry
├── built-in tools
├── domain tools
├── skills
├── MCP tools
└── external agents
```

MCP is a source and transport for capabilities, not an independent execution authority. Every
capability should declare:

- stable id and input schema;
- read-only or mutating behavior;
- required permissions;
- timeout and cancellation behavior;
- execution-environment requirements;
- structured result and artifact metadata.

Capability resolution occurs before a run starts. Authorization is checked again immediately
before execution.

### Memory

The sketch's memory component should be split into three stores:

1. **Conversation state** — messages and compacted context needed by the current agent.
2. **Run checkpoints** — durable state needed to restart or resume a run.
3. **Research memory** — reusable sources, findings, experiments, failures, and lessons from
   previous runs.

Conversation state belongs to the agent runtime, checkpoints to the run controller, and research
memory to an optional retrieval layer. They must not share one vague storage contract.

### Models

Models should be accessed through a **Model Router**:

```text
Agent Runtime
    -> Model Router
        ├── OpenAI-compatible adapter
        ├── Anthropic adapter
        ├── Gemini adapter
        ├── local/vLLM adapter
        └── deterministic fake adapter
```

The router normalizes messages, multimodal content, tools, tool calls, streaming, usage, finish
reasons, retries, and errors. Model-specific behavior must not leak into the run controller or
domain packs.

### Features

The sketch's “features” box should be separated into three explicit concepts:

- **Domain packs** describe domain instructions, capabilities, deliverables, and evaluators.
- **Workflows** coordinate multi-step research processes such as literature review, scientific
  discovery, paper reproduction, or experiment optimization.
- **Deliverables** define the output artifacts required for completion.

InternAgent's idea-generation and experiment cycle belongs in the workflow layer, not inside the
basic agent loop.

### Data and artifacts

Data should enter a run through an isolated workspace:

```text
workspace/
├── inputs/       # immutable declared task inputs
├── working/      # temporary agent and tool state
└── outputs/      # declared deliverables
```

An artifact inventory records:

- relative path;
- media type and kind;
- content hash;
- size;
- creator and producing tool call;
- validation state;
- source provenance.

The workspace stores bytes. The artifact inventory stores meaning and provenance.

### Controls

Controls are cross-cutting policies rather than a side component. They apply to every layer:

- model and tool authorization;
- filesystem containment;
- network access;
- secret exposure;
- human approval;
- token, time, cost, and concurrency budgets;
- audit events;
- retention and redaction.

Policy should be enforced in code. Prompt instructions may explain policy to the model but are not
the security boundary.

### Custom environments

Custom environments should become an **Execution Environment** or **Sandbox Provider** interface:

```text
Execution Environment
├── trusted local workspace
├── container sandbox
├── remote sandbox
├── GPU environment
└── domain-specific scientific environment
```

Tools declare the environment capabilities they require. The run controller provisions and
releases environments; individual tools do not create unmanaged execution contexts.

## Refined target architecture

```text
Task Manifest + Domain Pack
              │
              v
┌──────────────────── Run Controller ────────────────────┐
│ lifecycle, budgets, cancellation, checkpoints, events │
│                                                       │
│  ┌──────────────── Agent Runtime ───────────────────┐  │
│  │ prompt/context                                   │  │
│  │ model router                                     │  │
│  │ normalized tool-call loop                        │  │
│  │ context compaction                               │  │
│  └─────────────────────┬────────────────────────────┘  │
│                        │                               │
│  ┌─────────────────────v────────────────────────────┐  │
│  │ Capability Registry                             │  │
│  │ tools, skills, MCP, domain capabilities, agents │  │
│  └─────────────────────┬────────────────────────────┘  │
│                        │                               │
│          ┌─────────────v──────────────┐                │
│          │ Execution Environments    │                │
│          │ local, container, remote  │                │
│          └────────────────────────────┘                │
│                                                       │
│ Workspace ── Artifact Inventory ── Research Memory    │
└────────────────────────┬──────────────────────────────┘
                         │ terminal candidate
                 ┌───────v─────────┐
                 │ Completion Gate │
                 └───────┬─────────┘
                         │ accepted
                 ┌───────v─────────┐
                 │ Evaluator Engine│
                 └─────────────────┘
```

## Run data flow

```text
load task
  -> resolve domain pack
  -> resolve capabilities and evaluators
  -> create workspace and run record
  -> provision required execution environment
  -> start bounded agent loop
  -> append model, tool, artifact, and lifecycle events
  -> checkpoint after durable transitions
  -> validate required deliverables
  -> reject incomplete terminal candidates or accept completion
  -> run independent evaluators
  -> persist results and release environments
```

## Current repository alignment

Already implemented:

- Versioned task and domain-pack contracts
- Domain discovery
- Required input and evaluator validation
- Safe file and directory artifact paths
- Isolated run workspace preparation
- Starting `run.json` snapshot
- General-research and scientific-reproduction examples

Not yet implemented:

- Run state machine and append-only events
- Model adapter and router
- Executable tool/capability registry
- Actual agent runtime
- Artifact inventory and completion gate
- Evaluator engine
- Workflow plugin boundary
- Sandbox providers
- Persistent resume and cancellation

## Implementation plan

### Milestone 1 — Durable long-running spine

Build the run controller before connecting a real model:

1. Add `RunStatus`, `EventType`, and `RunEvent` contracts.
2. Add validated lifecycle transitions.
3. Add an atomic append-only `events.jsonl` writer.
4. Add sequence numbers and replay.
5. Add cancellation and deadline primitives.
6. Add checkpoint records and state reconstruction.
7. Add CLI commands to start, inspect, cancel, fail, and complete simulated runs.

Exit condition: a simulated run survives interruption and can reconstruct its state entirely from
the stored run manifest and events.

### Milestone 2 — Capability and model boundaries

1. Add tool and evaluator protocols.
2. Add duplicate-safe registries.
3. Add capability and authorization checks.
4. Implement safe file read/write tools.
5. Add the model adapter protocol.
6. Add a deterministic fake model.
7. Add one OpenAI-compatible model adapter.

Exit condition: all model, tool, and evaluator dependencies resolve before a run enters
`running`.

### Milestone 3 — Agent runtime

Adapt ResearchHarness behavior:

1. Bounded model/tool round loop
2. Provider retries and deadlines
3. Normalized native tool calls
4. Read-only parallel tool batching
5. Sequential mutation boundaries
6. Context compaction
7. Complete model/tool event capture
8. Cancellation propagation

Exit condition: the fake model completes deterministic file-based tasks and one opt-in live test
completes a small research task.

### Milestone 4 — Artifacts and evaluation

1. Record artifact hashes and provenance.
2. Validate required file and directory deliverables.
3. Reject incomplete completion attempts with corrective context.
4. Add deterministic evaluators.
5. Add versioned model-judge evaluation as an optional evaluator.
6. Support re-evaluating completed runs without rerunning the agent.

Exit condition: no run is marked complete without valid deliverables, and deterministic evaluation
is repeatable.

### Milestone 5 — Workflow plugins

Define a workflow interface and implement scientific discovery using InternAgent concepts:

1. Explicit workflow states and transitions
2. Specialized agent steps
3. Bounded concurrent research work
4. Experiment backend interface
5. Scoring and feedback
6. Fresh and incremental rounds
7. Resume support

Every agent step must use the same core runtime, events, artifacts, and evaluator contracts.

### Milestone 6 — Production environments and controls

Progressively adopt DeerFlow patterns:

1. Sandbox provider interface
2. Container or remote execution
3. Tool authorization middleware
4. Structured streaming
5. Persistent threads
6. Skills and deferred tool discovery
7. Bounded background subagents
8. API and UI layers

## Design rules

- Keep the run controller separate from the reasoning agent.
- Keep domain and workflow logic outside the core runtime.
- Treat completion and evaluation as different stages.
- Treat checkpoints and research memory as different stores.
- Treat MCP as a capability source, not a privileged bypass.
- Enforce controls in code, not only in prompts.
- Require declared budgets before starting long or expensive runs.
- Append events instead of rewriting history.
- Use the same execution path for CLI, API, scheduled, and resumed runs.
- Add subagents only after the single-agent runtime is observable and reliable.
