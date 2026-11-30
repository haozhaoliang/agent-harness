"""Model-provider boundary. The default provider is deterministic and offline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class PlannedCall:
    name: str
    arguments: dict[str, Any]
    purpose: str


@dataclass(frozen=True)
class ModelResponse:
    content: str
    tool_calls: tuple[PlannedCall, ...] = ()
    input_tokens: int = 0
    output_tokens: int = 0


class ModelProvider(Protocol):
    name: str

    def plan(self, task: str, tool_schemas: list[dict[str, Any]]) -> ModelResponse: ...

    def review(self, task: str, observations: list[dict[str, Any]]) -> ModelResponse: ...


class MockProvider:
    """Deterministic simulation; it does not claim to perform LLM reasoning."""

    name = "mock-sales-analyst"

    def plan(self, task: str, tool_schemas: list[dict[str, Any]]) -> ModelResponse:
        calls = (
            PlannedCall("query_sales_data", {"region": "all"}, "Load synthetic quarterly records and baseline metrics"),
            PlannedCall("calculator", {"expression": "1014000-663000"}, "Independently verify total profit"),
            PlannedCall("mcp_sales_summary", {}, "Verify aggregates through a real local MCP stdio call"),
        )
        available = {schema["function"]["name"] for schema in tool_schemas}
        calls = tuple(call for call in calls if call.name in available)
        return ModelResponse(
            content="[SIMULATED PLAN] Query data, verify arithmetic, cross-check via local MCP, then review anomalies.",
            tool_calls=calls,
            input_tokens=max(1, len(task) // 4),
            output_tokens=54,
        )

    def review(self, task: str, observations: list[dict[str, Any]]) -> ModelResponse:
        return ModelResponse(
            content=(
                "[SIMULATED OUTPUT] Sales analysis complete. FY revenue was 1,014,000; cost was 663,000; "
                "profit was 351,000 and gross margin was 34.62%. The main anomaly is West Q3 revenue, "
                "which fell 35.5% quarter over quarter and recovered in Q4. Recommended follow-up: validate "
                "West Q3 pipeline, pricing and order-loss records before operational decisions."
            ),
            input_tokens=max(1, len(str(observations)) // 4),
            output_tokens=79,
        )


class OpenAICompatibleProvider:
    """Configuration placeholder for OpenAI/Qwen-compatible endpoints.

    Network invocation is deliberately disabled in this MVP. Implementing the same
    protocol methods with an injected client enables a real provider later.
    """

    def __init__(self, model: str, base_url: str) -> None:
        self.name = model
        self.base_url = base_url

    def plan(self, task: str, tool_schemas: list[dict[str, Any]]) -> ModelResponse:
        raise RuntimeError("external model calls are disabled; use MockProvider for this demo")

    def review(self, task: str, observations: list[dict[str, Any]]) -> ModelResponse:
        raise RuntimeError("external model calls are disabled; use MockProvider for this demo")

