# Existing Research-Agent Implementation Analysis

## Scope and review method

The `../existing-projects` directory contains three agent systems with different purposes:

- **ResearchHarness** — a compact, general-purpose tool-calling agent runtime;
- **InternAgent** — a multi-agent scientific discovery and experiment-optimization workflow;
- **DeerFlow** — a production-oriented LangGraph super-agent platform.

The initial repository analysis covered their architecture, documentation, and selected core
files. A second implementation-level review traced the actual agent construction, model loop,
tool dispatch, state, experiment, completion, and evaluation paths. This document records that
deeper review. It does not claim that every source file in all three repositories was read; it
covers the execution paths relevant to designing this harness.

## Executive comparison

| Project | Primary abstraction | Execution model | Completion model | Evaluation model |
| --- | --- | --- | --- | --- |
| ResearchHarness | One tool-using agent | Hand-written bounded ReAct loop | Plain response with overridable artifact gate | Benchmark adapters outside core |
| InternAgent | Scientific discovery session | Specialized-agent state machine plus outer experiment rounds | Workflow reaches completed and experiments produce reports | Checklist-based LLM judge and task metrics |
| DeerFlow | Persistent super-agent thread | LangGraph `create_agent` plus middleware and checkpointer | Graph terminal response with middleware guardrails | Operational tracing; task-specific evaluation is external |

The projects should not be treated as three interchangeable implementations. They occupy three
layers that can inform this repository:

```text
ResearchHarness  -> compact model/tool execution substrate
InternAgent      -> optional scientific workflow and experiment layer
DeerFlow         -> production platform, extension, and operations patterns
```

## 1. ResearchHarness

### Positioning

ResearchHarness is the closest existing implementation to the runtime this repository needs. It
is deliberately small: one native tool-calling loop, one workspace root, a focused tool set, flat
traces, and benchmark-specific adapters outside the core.

Primary files reviewed:

- [`agent_base/react_agent.py`](../../existing-projects/ResearchHarness/agent_base/react_agent.py)
- [`agent_base/base.py`](../../existing-projects/ResearchHarness/agent_base/base.py)
- [`agent_base/context_compact.py`](../../existing-projects/ResearchHarness/agent_base/context_compact.py)
- [`agent_base/session_state.py`](../../existing-projects/ResearchHarness/agent_base/session_state.py)
- [`agent_base/trace_utils.py`](../../existing-projects/ResearchHarness/agent_base/trace_utils.py)
- [`agent_base/tools/tooling.py`](../../existing-projects/ResearchHarness/agent_base/tools/tooling.py)
- [`researchharness/runtime.py`](../../existing-projects/ResearchHarness/researchharness/runtime.py)
- [`benchmarks/ResearchClawBench/adapter.py`](../../existing-projects/ResearchHarness/benchmarks/ResearchClawBench/adapter.py)

### Agent construction

`MultiTurnReactAgent.__init__` builds and validates the runtime:

1. Merge built-in and custom tool maps.
2. Resolve the requested tool list.
3. Reject duplicate, unknown, or conflicting tool names.
4. Convert tools into OpenAI-compatible function schemas.
5. Resolve model, generation, retry, timeout, and token settings.
6. Construct an OpenAI-compatible client.
7. Record workspace, trace directory, round limit, and runtime limit.

The public Python API in `researchharness/runtime.py` exposes the same runtime through
`create_agent()` and `run_agent()`. It supports provider overrides, prompt files, explicit tool
sets, custom Python tools, images, workspace roots, traces, and execution budgets.

### Main execution loop

The real loop lives in `MultiTurnReactAgent._run_session`:

```text
validate prompt and workspace
    -> compose system and user messages
    -> initialize trace and session state
    -> check interruption, runtime, and token budgets
    -> compact old context when needed
    -> call the model with native tool schemas
    -> record the complete model request and response
    -> execute tool calls
    -> append tool results and optional image context
    -> persist state
    -> accept/reject a terminal response
    -> repeat until completion or a guardrail terminates the run
```

Important behavior:

- The loop is bounded by maximum rounds, wall-clock runtime, input tokens, and output tokens.
- Provider calls use retry with exponential backoff and a hard timeout.
- Context compaction summarizes older turn groups while retaining recent history.
- The exact model request, tool schema, response, and compaction payload are written to a flat
  JSONL trace.
- Session state is also persisted separately for debugging and continuation.
- A provider response truncated while emitting tool calls is not executed; the model receives a
  correction asking it to emit smaller calls.
- Empty terminal responses receive one corrective turn rather than silently succeeding.

### Tool dispatch

Tool calls are normalized from provider responses. The runtime then builds execution batches:

- adjacent read-only calls may run concurrently in a bounded thread pool;
- mutating calls form serialization boundaries;
- every call produces an API-compatible tool message and trace event;
- tool exceptions become visible tool results instead of crashing the entire loop;
- image-producing tools can add a separate multimodal context message for compatible models.

Filesystem tools resolve paths from one explicit workspace root. The shared tooling layer checks
path containment, sensitive paths, command safety, schemas, and sanitized subprocess
environments.

### Completion behavior

The base behavior accepts meaningful assistant text with no tool calls. `BaseAgent` provides
hooks to change this:

- `should_accept_plaintext_result`;
- `rejected_plaintext_result_message`;
- `should_accept_terminal_error`;
- `accepted_terminal_error_result_text`.

The ResearchClawBench adapter uses these hooks to require `report/report.md`. If the model tries
to finish before the report exists, the loop returns a corrective message and continues. If the
report exists but the final provider call fails, the adapter may recover completion because the
required artifact is already present.

### Strengths to reuse

- Small and inspectable execution loop
- Native provider tool calling
- Explicit workspace boundary
- Read-only parallelism with mutation ordering
- Budget enforcement and context compaction
- Complete flat traces
- Artifact-aware completion hooks
- Benchmark adapters outside the core

### Limitations to correct

- Domain behavior is mainly prompt/subclass based rather than a complete portable domain
  contract.
- The model, trace, tool, and lifecycle concerns are concentrated in a large runtime file.
- Run lifecycle events are less structured than DeerFlow's operational event system.
- Evaluation is not a first-class executable registry in the core.
- Local execution is bounded to a workspace but is not equivalent to a strong sandbox.

### Decision

Adapt and modularize this runtime rather than writing a new ReAct loop from zero. The desired
behavior should be separated behind model, tool, event, completion, and run-store interfaces so
it can operate with this repository's task and domain contracts.

## 2. InternAgent

### Positioning

InternAgent is a scientific discovery system rather than a generic agent harness. Its core value
is a structured research workflow that generates, critiques, evolves, ranks, implements, and
tests scientific ideas over multiple rounds.

Primary files reviewed:

- [`launch_discovery.py`](../../existing-projects/InternAgent/launch_discovery.py)
- [`internagent/stage.py`](../../existing-projects/InternAgent/internagent/stage.py)
- [`internagent/mas/interface.py`](../../existing-projects/InternAgent/internagent/mas/interface.py)
- [`internagent/mas/workflow/data_type.py`](../../existing-projects/InternAgent/internagent/mas/workflow/data_type.py)
- [`internagent/mas/workflow/orchestration_agent.py`](../../existing-projects/InternAgent/internagent/mas/workflow/orchestration_agent.py)
- [`internagent/experiments_utils_claude.py`](../../existing-projects/InternAgent/internagent/experiments_utils_claude.py)
- [`internagent/experiments_utils_iflow.py`](../../existing-projects/InternAgent/internagent/experiments_utils_iflow.py)
- [`internagent/sci_eval.py`](../../existing-projects/InternAgent/internagent/sci_eval.py)
- [`docs/sci_tasks.md`](../../existing-projects/InternAgent/docs/sci_tasks.md)

### System construction

`InternAgentInterface` initializes:

1. Model factory
2. Memory manager
3. Agent factory
4. Local function tools
5. Optional remote MCP tools
6. Specialized agent registry
7. Orchestration agent
8. Active session tracking

The specialized agents include deep research, survey, generation, reflection, scholar,
evolution, ranking, method development, refinement, and experience-related roles.

### Task model

The internal `Task` contains:

- id;
- research description;
- domain;
- constraints;
- background;
- optional reference-code path.

Scientific reproduction tasks add a richer directory convention:

```text
task_info.json
data/
target_study/paper.pdf
target_study/checklist.json
target_study/images/
related_work/
```

`launch_discovery.py` detects these scientific tasks and normalizes them into the prompt format
expected by the workflow.

### Inner multi-agent workflow

`OrchestrationAgent` stores each session and drives it through explicit states:

```text
INITIAL
  -> GENERATING
  -> REFLECTING
  -> EXTERNAL_DATA
  -> EVOLVING
  -> RANKING
  -> AWAITING_FEEDBACK
```

Feedback returns the session to reflection. After the configured idea iterations, the workflow
enters method development:

```text
METHOD_DEVELOPMENT
  -> REFLECTING
  -> EXTERNAL_DATA
  -> REFINING
  -> COMPLETED
```

Phase behavior:

- **Generation** creates hypotheses and baseline summaries.
- **Reflection** critiques ideas concurrently.
- **External data** uses scholar agents to gather supporting literature and evidence.
- **Evolution** creates child ideas incorporating critiques and evidence.
- **Ranking** scores candidates and selects top ids.
- **Method development** turns selected ideas into implementable methods.
- **Refinement** uses method critiques and additional evidence to produce final methods.

The session stores ideas, iterations, scores, feedback, top ideas, tool usage, and timestamps. The
memory manager persists state between phases.

### Outer discovery and experiment loop

`launch_discovery.py` wraps the inner workflow in larger discovery rounds:

```text
load or generate ideas
    -> select refined methods
    -> execute experiments or reports
    -> collect successful and failed runs
    -> generate reusable experiences
    -> optionally select the best result as the next baseline
    -> evolve the prompt
    -> begin the next round
```

Two loop modes exist:

- `fresh` starts each round from the original baseline;
- `incremental` promotes the best previous result into the next round's baseline.

Experiment execution is delegated to backends such as Claude Code, iFlow, OpenHands, and MCTS
variants. GPU allocation and bounded parallel experiment execution live in `stage.py`.

### Scientific evaluation

A scientific run is not useful without `report/report.md`. When it exists, the experiment layer
invokes `sci_eval.score_run`:

1. Load the task checklist.
2. Read the generated report.
3. Find generated and target images.
4. Score checklist items concurrently with a strict model judge.
5. Calculate the weighted score.
6. Write `final_info.json`.
7. Feed the score into the next experiment prompt.

This closes the optimization loop: experimental output becomes evaluation evidence, and
evaluation evidence influences the next run.

### Memory and prompt evolution

InternAgent maintains task-scoped experiment memory, an idea graph, and an experience library.
After discovery rounds it can extract reusable lessons and evolve the task prompt. In incremental
mode it also carries forward the strongest code and metrics.

### Strengths to reuse

- Explicit scientific task materials and checklists
- Multi-phase idea-to-method workflow
- Concurrent specialized-agent phases
- Experiment backend abstraction
- Fresh versus incremental optimization modes
- Automated report scoring
- Memory derived from actual experimental outcomes
- Resume support for long discovery campaigns

### Limitations to correct

- The scientific-discovery workflow is tightly coupled to the application.
- Domain is frequently passed as prompt context rather than resolving a formal capability pack.
- Workflow, experiment, filesystem, and evaluation conventions are interdependent.
- Several execution backends and result shapes require normalization.
- The orchestration is too specialized to become the general harness core.

### Decision

Treat InternAgent's workflow as an optional workflow plugin for scientific discovery and paper
reproduction. Reuse its task packaging, state-machine concepts, experiment iteration, and
evaluation feedback loop while executing individual agent steps through the common runtime.

## 3. DeerFlow

### Positioning

DeerFlow is a mature super-agent platform. It provides persistent threads, streaming, model
selection, middleware, skills, memory, MCP tools, sandboxes, subagents, extensions, APIs, and a
frontend. It is the strongest operations reference but the heaviest starting point.

Primary files and guides reviewed:

- [`backend/packages/harness/deerflow/agents/lead_agent/agent.py`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/agents/lead_agent/agent.py)
- [`backend/packages/harness/deerflow/agents/lead_agent/prompt.py`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/agents/lead_agent/prompt.py)
- [`backend/packages/harness/deerflow/agents/thread_state.py`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/agents/thread_state.py)
- [`backend/packages/harness/deerflow/tools/tools.py`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/tools/tools.py)
- [`backend/packages/harness/deerflow/subagents/executor.py`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/subagents/executor.py)
- [`backend/packages/harness/deerflow/client.py`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/client.py)
- [`backend/packages/harness/deerflow/agents/AGENTS.md`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/agents/AGENTS.md)
- [`backend/packages/harness/deerflow/subagents/AGENTS.md`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/subagents/AGENTS.md)
- [`backend/packages/harness/deerflow/tools/AGENTS.md`](../../existing-projects/deer-flow/backend/packages/harness/deerflow/tools/AGENTS.md)

### Agent construction

`make_lead_agent` and `_make_lead_agent` perform a full runtime assembly:

1. Freeze and validate checkpoint mode.
2. Resolve the authenticated user identity.
3. Resolve custom-agent configuration and runtime overrides.
4. Select and authorize the model.
5. Load available skills.
6. Assemble configured, built-in, MCP, ACP, memory, and subagent tools.
7. Apply tool authorization and deferred-tool discovery.
8. Build the middleware chain.
9. Render the system prompt.
10. Call LangChain's `create_agent` with the model, tools, middleware, and `ThreadState` schema.

Unlike ResearchHarness, DeerFlow delegates the basic model/tool cycle to LangGraph and expresses
most product behavior through middleware and state channels.

### Tool assembly

`get_available_tools` combines:

- tools loaded dynamically from `config.yaml`;
- built-ins such as clarification, file presentation, uploads, and skill review;
- the vision tool when the selected model supports images;
- cached MCP tools;
- ACP external-agent invocation;
- the `task` subagent tool when delegation is enabled.

It rejects or hides unsafe host-bash configurations, wraps async-only tools for synchronous
callers, warns about schema/runtime name mismatches, and deduplicates tools by name.

### Middleware architecture

The lead middleware chain supplies most operational behavior:

- runtime authorization;
- dynamic date and memory context;
- deterministic skill activation;
- active-skill tool policy;
- durable summaries, skills, and delegation context;
- context summarization;
- plan/todo support;
- token usage;
- title and long-term memory updates;
- vision context;
- deferred MCP routing and schema promotion;
- strict system-message coalescing;
- subagent concurrency and total limits;
- loop detection;
- token budgets;
- extension middleware;
- empty-terminal-response recovery;
- length and safety finish-reason handling;
- human clarification.

Ordering is part of the contract because before/after model hooks may execute in different
directions. This is powerful but substantially more complex than a small direct loop.

### Persistent thread state

`ThreadState` extends the standard agent message state with:

- sandbox and thread-data information;
- title and artifacts;
- todos and uploads;
- viewed images;
- goals;
- promoted deferred tools;
- delegation ledger;
- active skill context;
- durable summary text.

Custom reducers merge artifacts, messages, goals, delegations, promoted tools, and skill context.
Full and delta checkpoint modes allow persistent conversations and efficient long histories.

### Subagent execution

The `task` tool submits work to `SubagentExecutor`. Subagents run in an isolated event-loop and
thread-pool boundary, use filtered tools, do not inherit a resumable checkpointer, and stream
structured lifecycle events:

```text
task_started
-> task_running / step events
-> task_completed | task_failed | task_timed_out
```

Concurrency, total delegations, turns, tokens, loops, cancellation, and timeouts are separately
bounded. Terminal usage and stop reasons are returned to the lead agent and persisted for UI
reloads.

### Runtime and serving

The same harness is consumed by both the Gateway and the embedded `DeerFlowClient`. Streams carry
state snapshots, message deltas, custom events, and final usage. Run and subagent events are
persisted so work can be inspected after streaming completes.

### Strengths to reuse

- Strict harness/application dependency direction
- Middleware as an extension boundary
- Rich persistent run and thread state
- Structured streaming and lifecycle events
- Tool authorization and deferred discovery
- Sandbox provider abstraction
- Skills, memory, and extension registries
- Subagent budget and lifecycle controls
- Embedded and HTTP paths sharing one runtime

### Limitations for this repository

- High conceptual and dependency weight
- Product requirements are deeply represented in middleware and state
- LangGraph checkpoint and stream semantics add operational complexity
- It is not designed around benchmark task/evaluator contracts
- Starting with its entire topology would make the core harder to inspect and compare

### Decision

Adopt DeerFlow patterns progressively after the compact runtime is working: structured events,
state reducers, tool authorization, sandbox providers, middleware extension points, streaming,
and eventually bounded subagents. Do not copy the whole application topology into the initial
core.

## 4. Combined architecture for this repository

The three systems suggest a layered design:

```text
task + domain contracts                         (current repository)
        │
        v
compact model/tool runtime                      (adapt ResearchHarness)
        │
        ├── artifact completion gate
        ├── evaluator engine
        └── append-only run events
        │
        v
optional research workflows                     (adapt InternAgent)
        │
        ├── deep research
        ├── scientific discovery
        └── paper reproduction
        │
        v
optional production platform capabilities       (adapt DeerFlow patterns)
        ├── middleware
        ├── sandbox providers
        ├── persistent threads
        ├── API and UI
        └── bounded subagents
```

### What belongs in the core

- Versioned task and domain contracts
- Model adapter protocol
- Tool and evaluator registries
- Bounded single-agent runtime
- Workspace and artifact rules
- Run lifecycle and append-only events
- Completion gate
- Independent evaluation

### What belongs outside the core

- Scientific idea-generation state machines
- Benchmark-specific prompts and answer formats
- Experiment backend details
- Long-term memory strategies
- Multi-user APIs and frontend state
- Scheduling
- Subagent orchestration

## 5. Concrete reuse plan

### From ResearchHarness

Extract behavior, tests, and small components for:

- normalized provider responses and native tool calls;
- budgeted round loop;
- context compaction;
- read-only parallel tool batching;
- flat model/tool trace payloads;
- artifact-aware terminal hooks;
- fake-provider end-to-end tests.

Refactor these behind this repository's interfaces rather than copying the monolithic class
unchanged.

### From InternAgent

Define a workflow interface capable of representing:

- state and transition handlers;
- specialized-agent steps;
- bounded concurrent work;
- experiment execution;
- ranking and baseline promotion;
- evaluator feedback;
- resume and multi-round campaigns.

Implement scientific discovery as the first optional workflow after the basic runtime and
evaluator engine are stable.

### From DeerFlow

Use as design reference for:

- structured event envelopes;
- runtime state reducers;
- tool authorization at discovery and execution time;
- sandbox provider interfaces;
- middleware ordering contracts;
- streaming consumers;
- bounded background subagent work.

## 6. Corrections to the initial plan

The initial build plan was directionally correct about contracts, run lifecycle, tools,
evaluation, and isolation. The implementation-level review adds two important corrections:

1. The provider-neutral agent phase should **adapt and modularize ResearchHarness's proven loop**,
   not imply a greenfield ReAct implementation.
2. Workflow support should be explicit. InternAgent's scientific discovery cycle belongs in a
   workflow-plugin layer between the core runtime and optional product platform features.

The plan in [`build-plan.md`](build-plan.md) now reflects the first correction. The workflow layer
will be specified in detail when the single-agent runtime and evaluator engine are operational.
