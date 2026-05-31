from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class RunCreateRequest(BaseModel):
    ship_month: str            # YYYY-MM-01
    demand_source: str = "forecast"
    optimizer_iterations: int = 20_000
    forecast_filename: str | None = None  # name of a previously uploaded Bucket-2 file


class RunStatusOut(BaseModel):
    id: str
    status: str                # pending | running | done | failed
    ship_month: str
    demand_source: str
    optimizer_iterations: int | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_message: str | None
    result_summary: dict | None = None


class RunResultOut(BaseModel):
    id: str
    status: str
    total_cost: float | None
    base_cost: float | None
    hub_penalty_total: float | None
    savings_vs_greedy: float | None
    cost_per_package: float | None
    total_packages: int | None
    improvement_pct: float | None
    carrier_volume_report: list | None
    lot_assignments: list | None   # first 1000 rows for the UI table
    cost_history: list | None
    demand_breakdown: list | None  # packages by warehouse / order_type / batch
