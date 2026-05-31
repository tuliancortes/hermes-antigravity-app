from __future__ import annotations

from pydantic import BaseModel


# ─── Carrier volume ───────────────────────────────────────────────────────────

class VolumeConstraintIn(BaseModel):
    carrier: str
    volume_min: float = 0.0
    volume_max: float | None = None


class VolumeConstraintOut(VolumeConstraintIn):
    id: int


# ─── Carrier batch ────────────────────────────────────────────────────────────

class BatchConstraintIn(BaseModel):
    warehouse: str
    carrier: str
    order_type: str
    max_batch_allowed: int = 99


class BatchConstraintOut(BatchConstraintIn):
    id: int


# ─── Hub penalty ─────────────────────────────────────────────────────────────

class HubPenaltyIn(BaseModel):
    warehouse: str
    max_free_hubs: int = 7
    penalty_per_extra: float = 10_000.0


class HubPenaltyOut(HubPenaltyIn):
    id: int


# ─── Forecast split config ────────────────────────────────────────────────────

class ForecastSplitIn(BaseModel):
    type_a_pct: float = 0.91
    type_c_pct: float = 0.362
    type_e_pct: float = 0.265
    seg_a_batch_pct: float = 0.83
    seg_b_batch_pct: float = 0.87
    seg_c_batch_pct: float = 0.78
    type_a_wh: str = "wh_01"
    type_b_wh: str = "wh_01"
    type_c_wh: str = "wh_02"
    type_d_wh: str = "wh_02"
    type_e_wh: str = "wh_02"
    type_f_wh: str = "wh_02"


class ForecastSplitOut(ForecastSplitIn):
    id: int
