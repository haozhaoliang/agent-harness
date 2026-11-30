"""Original synthetic company sales data used by the offline demo."""

from __future__ import annotations

from typing import Any

SALES: tuple[dict[str, Any], ...] = (
    {"quarter": "Q1", "region": "East", "revenue": 128_000, "cost": 82_000, "orders": 320},
    {"quarter": "Q1", "region": "West", "revenue": 112_000, "cost": 74_000, "orders": 280},
    {"quarter": "Q2", "region": "East", "revenue": 136_000, "cost": 86_000, "orders": 335},
    {"quarter": "Q2", "region": "West", "revenue": 121_000, "cost": 79_000, "orders": 297},
    {"quarter": "Q3", "region": "East", "revenue": 149_000, "cost": 91_000, "orders": 360},
    {"quarter": "Q3", "region": "West", "revenue": 78_000, "cost": 72_000, "orders": 205},
    {"quarter": "Q4", "region": "East", "revenue": 158_000, "cost": 96_000, "orders": 382},
    {"quarter": "Q4", "region": "West", "revenue": 132_000, "cost": 83_000, "orders": 315},
)


def sales_summary() -> dict[str, Any]:
    revenue = sum(row["revenue"] for row in SALES)
    cost = sum(row["cost"] for row in SALES)
    orders = sum(row["orders"] for row in SALES)
    west = [row for row in SALES if row["region"] == "West"]
    west_changes = [
        round((current["revenue"] - previous["revenue"]) / previous["revenue"] * 100, 1)
        for previous, current in zip(west, west[1:])
    ]
    return {
        "revenue": revenue,
        "cost": cost,
        "profit": revenue - cost,
        "margin_pct": round((revenue - cost) / revenue * 100, 2),
        "orders": orders,
        "average_order_value": round(revenue / orders, 2),
        "anomaly": "West Q3 revenue fell 35.5% QoQ before recovering in Q4",
        "west_qoq_pct": west_changes,
    }

