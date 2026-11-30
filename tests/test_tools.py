import pytest

from agent_harness.tools import calculator, default_registry, query_sales_data


def test_calculator_accepts_arithmetic_and_rejects_code():
    assert calculator("(12 + 3) * 2") == 30
    with pytest.raises(ValueError):
        calculator("__import__('os').system('echo unsafe')")


def test_sales_data_is_synthetic_and_has_expected_metrics():
    result = query_sales_data("all")
    assert result["source"] == "synthetic"
    assert result["company_summary"]["profit"] == 351_000
    assert "West Q3" in result["company_summary"]["anomaly"]


def test_registry_rejects_unregistered_tool():
    registry = default_registry(include_mcp=False)
    with pytest.raises(ValueError, match="allow-listed"):
        registry.invoke("shell", {"command": "whoami"})

