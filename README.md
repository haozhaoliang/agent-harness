# Agent Harness

A compact, model-agnostic execution framework for stateful AI-agent workflows. It combines a LangGraph state machine, role-oriented execution nodes, local function tools, an MCP round trip, durable checkpoints, and human approval.

The default `MockProvider` is deterministic and offline. Its plan and report are explicitly labelled **simulated**; it does not demonstrate real LLM reasoning.

## Demo flow

`task → simulated plan → allow-listed tools → review → interrupt → human approve/reject → final output`

The bundled scenario uses synthetic quarterly sales data. It queries the records, verifies profit with a safe arithmetic parser, cross-checks the summary through a local MCP stdio server, identifies a West Q3 anomaly, and pauses before delivery.

## Run

Requires Python 3.11 and `uv`.

```bash
uv sync
uv run streamlit run app.py
```

Open the local URL shown by Streamlit, run the default task, inspect the trace, then approve or reject the final report. A terminal smoke demo is also available:

```bash
uv run python scripts/demo.py
uv run pytest
```

State and LangGraph checkpoints are stored in `data/agent_harness.sqlite`. The UI exposes the thread ID used for recovery.

## Architecture and design patterns

- **Graph-based orchestration:** Planner, Executor, Reviewer, approval, and finalization are explicit state-machine nodes with conditional transitions.
- **Ports and adapters:** `ModelProvider` isolates model-specific behavior from orchestration. The offline provider and the OpenAI-compatible boundary implement the same protocol.
- **Command registry:** `ToolRegistry` exposes OpenAI-style function schemas and dispatches only explicitly registered commands.
- **Safe local execution:** the calculator evaluates a restricted Python AST; the data tool reads only the bundled synthetic dataset.
- **Protocol adapter:** `mcp_sales_summary` bridges the registry to `agent_harness.mcp_server` through an actual MCP stdio session.
- **Checkpointed state:** LangGraph `SqliteSaver` persists graph checkpoints, while `TaskStore` records task snapshots and execution events.
- **Human-in-the-loop:** the graph uses `interrupt` and `Command(resume=...)`, allowing a process to stop before delivery and continue from the same thread ID.
- **Resource governance:** model-call and step budgets, per-operation timeouts, bounded retries, and error records constrain execution.
- **Observable evaluation:** tool traces, simulated token usage, and a declared deterministic rubric make the offline path inspectable.

## Safety and operational boundaries

There is no shell tool, browser control, customer data, or external model request. `.env` and runtime databases are ignored. Do not add secrets to source control.

The project implements multiple **roles within one workflow**. It does not provide independent multi-agent orchestration, distributed workers, production authentication, or a general-purpose sandbox. External model execution is intentionally disabled; the OpenAI-compatible class is an integration boundary rather than a live client.

## Dependencies and attribution

This repository depends on LangGraph, the Model Context Protocol Python SDK, Streamlit, and their transitive packages as recorded in `uv.lock`. These dependencies are installed from their upstream distributions and are not vendored here; their respective copyright notices and license terms remain in effect. No license is granted for this repository beyond an explicitly included repository license. See [README.zh-CN.md](README.zh-CN.md) for Chinese documentation.
