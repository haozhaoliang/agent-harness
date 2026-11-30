"""Cheap deterministic demo evaluation (not an LLM judge)."""

from __future__ import annotations

from typing import Any


def evaluate_result(state: dict[str, Any]) -> dict[str, Any]:
    report = state.get("final_output", "") or state.get("draft_report", "")
    required = ("1,014,000", "351,000", "34.62%", "West Q3")
    checks = {item: item in report for item in required}
    tool_ok = bool(state.get("tool_calls")) and all(call.get("status") == "ok" for call in state["tool_calls"])
    score = (sum(checks.values()) + int(tool_ok)) / (len(checks) + 1)
    return {
        "method": "deterministic rubric (not an LLM judge)",
        "success": score >= 0.8 and state.get("approval_status") == "approved",
        "score": round(score, 2),
        "checks": checks,
        "tools_succeeded": tool_ok,
    }

