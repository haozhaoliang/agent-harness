"""Allow-listed tools and a small unified registration interface."""

from __future__ import annotations

import ast
import json
import operator
from dataclasses import dataclass
from typing import Any, Callable

from .data import SALES, sales_summary


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    function: Callable[..., Any]

    def function_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"tool already registered: {spec.name}")
        self._tools[spec.name] = spec

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.function_schema() for tool in self._tools.values()]

    def invoke(self, name: str, arguments: dict[str, Any]) -> Any:
        if name not in self._tools:
            raise ValueError(f"tool is not allow-listed: {name}")
        return self._tools[name].function(**arguments)


_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def calculator(expression: str) -> float | int:
    """Evaluate numeric arithmetic only; names, calls and attributes are rejected."""
    if len(expression) > 200:
        raise ValueError("expression is too long")
    tree = ast.parse(expression, mode="eval")

    def evaluate(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("exponent is outside the safe range")
            return _BINARY[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](evaluate(node.operand))
        raise ValueError("only numeric arithmetic is allowed")

    result = evaluate(tree)
    if abs(float(result)) > 1e15:
        raise ValueError("result is outside the safe range")
    return result


def query_sales_data(region: str = "all") -> dict[str, Any]:
    """Return synthetic rows plus deterministic aggregate metrics."""
    normalized = region.strip().lower()
    if normalized not in {"all", "east", "west"}:
        raise ValueError("region must be one of: all, east, west")
    rows = list(SALES) if normalized == "all" else [r for r in SALES if r["region"].lower() == normalized]
    return {"source": "synthetic", "rows": rows, "company_summary": sales_summary()}


def call_mcp_sales_summary() -> dict[str, Any]:
    """Call the local MCP server over stdio (an actual protocol round trip)."""
    from .mcp_client import call_sales_summary_sync

    return call_sales_summary_sync()


def default_registry(include_mcp: bool = True) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(ToolSpec(
        "query_sales_data",
        "Query allow-listed original synthetic enterprise sales data.",
        {"type": "object", "properties": {"region": {"type": "string", "enum": ["all", "East", "West"]}}},
        query_sales_data,
    ))
    registry.register(ToolSpec(
        "calculator",
        "Evaluate a bounded arithmetic expression without eval or shell access.",
        {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]},
        calculator,
    ))
    if include_mcp:
        registry.register(ToolSpec(
            "mcp_sales_summary",
            "Fetch aggregate sales metrics from the local MCP server over stdio.",
            {"type": "object", "properties": {}},
            call_mcp_sales_summary,
        ))
    return registry


def json_result(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)

