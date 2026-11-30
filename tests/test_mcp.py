from agent_harness.mcp_client import call_sales_summary_sync


def test_real_local_mcp_round_trip():
    result = call_sales_summary_sync()
    # Current MCP SDKs may wrap structured content under the tool result key.
    summary = result.get("result", result)
    assert summary["revenue"] == 1_014_000
    assert summary["profit"] == 351_000

