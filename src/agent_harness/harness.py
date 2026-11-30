"""LangGraph Planner/Executor/Reviewer runtime with resumable approval."""

from __future__ import annotations

import sqlite3
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Literal, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .evaluation import evaluate_result
from .providers import MockProvider, ModelProvider, ModelResponse
from .storage import TaskStore, public_snapshot
from .tools import ToolRegistry, default_registry, json_result


class AgentState(TypedDict, total=False):
    task: str
    phase: str
    plan_summary: str
    plan: list[dict[str, Any]]
    current_step: int
    tool_calls: list[dict[str, Any]]
    observations: list[dict[str, Any]]
    draft_report: str
    final_output: str
    approval_status: str
    approval_feedback: str
    model_calls: int
    input_tokens: int
    output_tokens: int
    errors: list[str]
    started_at: float
    max_steps: int
    max_model_calls: int


@dataclass(frozen=True)
class RunResult:
    thread_id: str
    status: Literal["awaiting_approval", "completed", "rejected", "failed"]
    state: dict[str, Any]
    interrupt: dict[str, Any] | None = None


class BudgetExceeded(RuntimeError):
    pass


class AgentHarness:
    def __init__(
        self,
        *,
        provider: ModelProvider | None = None,
        registry: ToolRegistry | None = None,
        db_path: str | Path = "data/agent_harness.sqlite",
        max_steps: int = 6,
        max_model_calls: int = 3,
        operation_timeout: float = 10.0,
        retries: int = 1,
    ) -> None:
        self.provider = provider or MockProvider()
        self.registry = registry or default_registry()
        self.max_steps = max_steps
        self.max_model_calls = max_model_calls
        self.operation_timeout = operation_timeout
        self.retries = retries
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._checkpoint_connection = sqlite3.connect(path, check_same_thread=False)
        self.checkpointer = SqliteSaver(self._checkpoint_connection)
        self.store = TaskStore(path)
        self.graph = self._build_graph().compile(checkpointer=self.checkpointer)

    def _timed(self, operation: Callable[[], Any]) -> Any:
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(operation)
        try:
            return future.result(timeout=self.operation_timeout)
        except FutureTimeout as exc:
            future.cancel()
            raise TimeoutError(f"operation exceeded {self.operation_timeout:.1f}s") from exc
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def _with_retry(self, operation: Callable[[], Any]) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                return self._timed(operation)
            except Exception as exc:  # recorded in state by the caller
                last_error = exc
                if attempt < self.retries:
                    time.sleep(0.05 * (attempt + 1))
        assert last_error is not None
        raise last_error

    def _model_call(self, state: AgentState, operation: Callable[[], ModelResponse]) -> ModelResponse:
        if state.get("model_calls", 0) >= state["max_model_calls"]:
            raise BudgetExceeded("model call budget exhausted")
        return self._with_retry(operation)

    def _planner(self, state: AgentState) -> dict[str, Any]:
        try:
            response = self._model_call(state, lambda: self.provider.plan(state["task"], self.registry.schemas()))
            plan = [asdict(call) for call in response.tool_calls][: state["max_steps"]]
            return {
                "phase": "executing",
                "plan_summary": response.content,
                "plan": plan,
                "model_calls": state.get("model_calls", 0) + 1,
                "input_tokens": state.get("input_tokens", 0) + response.input_tokens,
                "output_tokens": state.get("output_tokens", 0) + response.output_tokens,
            }
        except Exception as exc:
            return {"phase": "failed", "errors": [*state.get("errors", []), f"planner: {exc}"], "plan": []}

    def _executor(self, state: AgentState) -> dict[str, Any]:
        index = state.get("current_step", 0)
        call = state["plan"][index]
        started = time.monotonic()
        record = {"step": index + 1, "tool": call["name"], "arguments": call["arguments"], "purpose": call["purpose"]}
        try:
            value = self._with_retry(lambda: self.registry.invoke(call["name"], call["arguments"]))
            record.update(status="ok", result=value, duration_ms=round((time.monotonic() - started) * 1000, 1))
        except Exception as exc:
            record.update(status="error", error=str(exc), duration_ms=round((time.monotonic() - started) * 1000, 1))
        observation = {"tool": call["name"], "status": record["status"], "content": json_result(record.get("result", record.get("error")))}
        return {
            "current_step": index + 1,
            "tool_calls": [*state.get("tool_calls", []), record],
            "observations": [*state.get("observations", []), observation],
        }

    def _reviewer(self, state: AgentState) -> dict[str, Any]:
        if state.get("phase") == "failed":
            return {"draft_report": "Execution failed before a plan could be produced."}
        if state.get("current_step", 0) < len(state.get("plan", [])):
            return {"phase": "executing"}
        try:
            response = self._model_call(state, lambda: self.provider.review(state["task"], state.get("observations", [])))
            return {
                "phase": "awaiting_approval",
                "draft_report": response.content,
                "model_calls": state.get("model_calls", 0) + 1,
                "input_tokens": state.get("input_tokens", 0) + response.input_tokens,
                "output_tokens": state.get("output_tokens", 0) + response.output_tokens,
            }
        except Exception as exc:
            return {
                "phase": "awaiting_approval",
                "draft_report": f"[SIMULATED OUTPUT UNAVAILABLE] Review stopped: {exc}",
                "errors": [*state.get("errors", []), f"reviewer: {exc}"],
            }

    def _approval(self, state: AgentState) -> dict[str, Any]:
        decision = interrupt({
            "kind": "final_report_approval",
            "message": "Review the simulated report before final delivery.",
            "draft_report": state.get("draft_report", ""),
        })
        approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
        feedback = decision.get("feedback", "") if isinstance(decision, dict) else ""
        return {"approval_status": "approved" if approved else "rejected", "approval_feedback": feedback}

    def _finalizer(self, state: AgentState) -> dict[str, Any]:
        if state.get("approval_status") == "approved":
            output = state.get("draft_report", "")
            phase = "completed"
        else:
            output = f"Final delivery rejected by human reviewer. Feedback: {state.get('approval_feedback') or 'none'}"
            phase = "rejected"
        return {"phase": phase, "final_output": output}

    @staticmethod
    def _after_planner(state: AgentState) -> Literal["executor", "reviewer"]:
        return "executor" if state.get("plan") else "reviewer"

    @staticmethod
    def _after_reviewer(state: AgentState) -> Literal["executor", "approval"]:
        return "executor" if state.get("phase") == "executing" else "approval"

    def _build_graph(self) -> StateGraph:
        graph = StateGraph(AgentState)
        graph.add_node("planner", self._planner)
        graph.add_node("executor", self._executor)
        graph.add_node("reviewer", self._reviewer)
        graph.add_node("human_approval", self._approval)
        graph.add_node("finalizer", self._finalizer)
        graph.add_edge(START, "planner")
        graph.add_conditional_edges("planner", self._after_planner, {"executor": "executor", "reviewer": "reviewer"})
        graph.add_edge("executor", "reviewer")
        graph.add_conditional_edges("reviewer", self._after_reviewer, {"executor": "executor", "approval": "human_approval"})
        graph.add_edge("human_approval", "finalizer")
        graph.add_edge("finalizer", END)
        return graph

    @staticmethod
    def _config(thread_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": thread_id}}

    def _result(self, thread_id: str, output: dict[str, Any]) -> RunResult:
        snapshot = dict(self.graph.get_state(self._config(thread_id)).values)
        interrupts = output.get("__interrupt__", ())
        interrupt_value = interrupts[0].value if interrupts else None
        phase = snapshot.get("phase", "failed")
        status = "awaiting_approval" if interrupts else (phase if phase in {"completed", "rejected"} else "failed")
        self.store.save(thread_id, snapshot.get("task", ""), status, public_snapshot(snapshot))
        return RunResult(thread_id, status, snapshot, interrupt_value)

    def start(self, task: str, *, thread_id: str | None = None) -> RunResult:
        thread_id = thread_id or uuid.uuid4().hex
        initial: AgentState = {
            "task": task,
            "phase": "planning",
            "plan": [],
            "current_step": 0,
            "tool_calls": [],
            "observations": [],
            "model_calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "errors": [],
            "started_at": time.time(),
            "max_steps": self.max_steps,
            "max_model_calls": self.max_model_calls,
            "approval_status": "pending",
        }
        output = self.graph.invoke(initial, config=self._config(thread_id))
        return self._result(thread_id, output)

    def resume(self, thread_id: str, *, approved: bool, feedback: str = "") -> RunResult:
        output = self.graph.invoke(Command(resume={"approved": approved, "feedback": feedback}), config=self._config(thread_id))
        return self._result(thread_id, output)

    def inspect(self, thread_id: str) -> dict[str, Any] | None:
        return self.store.load(thread_id)

    @staticmethod
    def evaluate(result: RunResult) -> dict[str, Any]:
        return evaluate_result(result.state)

