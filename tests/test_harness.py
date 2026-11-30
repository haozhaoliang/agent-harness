from agent_harness import AgentHarness
import time

from agent_harness.tools import ToolRegistry, ToolSpec, calculator, default_registry


def make_harness(tmp_path, **kwargs):
    return AgentHarness(
        registry=default_registry(include_mcp=False),
        db_path=tmp_path / "test.sqlite",
        operation_timeout=2,
        **kwargs,
    )


def test_workflow_pauses_and_resumes_with_checkpoint(tmp_path):
    harness = make_harness(tmp_path)
    paused = harness.start("Analyze the synthetic sales data")
    assert paused.status == "awaiting_approval"
    assert paused.interrupt["kind"] == "final_report_approval"
    assert len(paused.state["tool_calls"]) == 2

    # A new runtime proves that recovery is backed by SQLite, not process memory.
    recovered = make_harness(tmp_path)
    completed = recovered.resume(paused.thread_id, approved=True, feedback="looks good")
    assert completed.status == "completed"
    assert completed.state["approval_status"] == "approved"
    assert recovered.evaluate(completed)["success"] is True


def test_rejection_prevents_final_delivery(tmp_path):
    harness = make_harness(tmp_path)
    paused = harness.start("Analyze sales")
    rejected = harness.resume(paused.thread_id, approved=False, feedback="check anomaly")
    assert rejected.status == "rejected"
    assert "check anomaly" in rejected.state["final_output"]


def test_model_call_budget_is_enforced(tmp_path):
    harness = make_harness(tmp_path, max_model_calls=1)
    paused = harness.start("Analyze sales")
    assert paused.status == "awaiting_approval"
    assert any("budget exhausted" in error for error in paused.state["errors"])


def test_tool_timeout_is_recorded_and_workflow_still_reaches_review(tmp_path):
    registry = ToolRegistry()
    registry.register(ToolSpec(
        "query_sales_data", "slow test tool", {"type": "object", "properties": {}},
        lambda region="all": (time.sleep(0.05), {"source": "synthetic"})[1],
    ))
    registry.register(ToolSpec(
        "calculator", "calculator", {"type": "object", "properties": {}}, calculator,
    ))
    harness = AgentHarness(
        registry=registry,
        db_path=tmp_path / "timeout.sqlite",
        operation_timeout=0.005,
        retries=0,
    )
    paused = harness.start("Analyze sales")
    assert paused.status == "awaiting_approval"
    assert paused.state["tool_calls"][0]["status"] == "error"
    assert "exceeded" in paused.state["tool_calls"][0]["error"]

