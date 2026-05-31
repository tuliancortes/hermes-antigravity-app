"""
CRUD for Bucket-3 constraint tables:
  - carrier_volume_constraints
  - carrier_batch_constraints
  - hub_penalty_config
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from balun.api.deps import DB, CurrentUser
from balun.api.schemas.constraints import (
    BatchConstraintIn, BatchConstraintOut,
    ForecastSplitIn, ForecastSplitOut,
    HubPenaltyIn, HubPenaltyOut,
    VolumeConstraintIn, VolumeConstraintOut,
)
from balun.db.models import (
    CarrierBatchConstraint, CarrierVolumeConstraint,
    ForecastSplitConfig, HubPenaltyConfig,
)

router = APIRouter()


# ─── Carrier volume constraints ───────────────────────────────────────────────

@router.get("/volume", response_model=list[VolumeConstraintOut])
async def list_volume(db: DB, current_user: CurrentUser):
    rows = await db.execute(
        select(CarrierVolumeConstraint)
        .where(CarrierVolumeConstraint.tenant_id == current_user.tenant_id)
        .order_by(CarrierVolumeConstraint.carrier)
    )
    return [VolumeConstraintOut(id=r.id, carrier=r.carrier,
                                volume_min=r.volume_min, volume_max=r.volume_max)
            for r in rows.scalars()]


@router.post("/volume", response_model=VolumeConstraintOut, status_code=201)
async def upsert_volume(body: VolumeConstraintIn, db: DB, current_user: CurrentUser):
    existing = await db.execute(
        select(CarrierVolumeConstraint).where(
            CarrierVolumeConstraint.tenant_id == current_user.tenant_id,
            CarrierVolumeConstraint.carrier == body.carrier.lower(),
        )
    )
    row = existing.scalar_one_or_none()
    if row:
        row.volume_min = body.volume_min
        row.volume_max = body.volume_max
    else:
        row = CarrierVolumeConstraint(
            tenant_id=current_user.tenant_id,
            carrier=body.carrier.lower(),
            volume_min=body.volume_min,
            volume_max=body.volume_max,
        )
        db.add(row)
    await db.commit()
    await db.refresh(row)
    return VolumeConstraintOut(id=row.id, carrier=row.carrier,
                               volume_min=row.volume_min, volume_max=row.volume_max)


@router.delete("/volume/{carrier}", status_code=204)
async def delete_volume(carrier: str, db: DB, current_user: CurrentUser):
    existing = await db.execute(
        select(CarrierVolumeConstraint).where(
            CarrierVolumeConstraint.tenant_id == current_user.tenant_id,
            CarrierVolumeConstraint.carrier == carrier.lower(),
        )
    )
    row = existing.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    await db.delete(row)
    await db.commit()


# ─── Carrier batch constraints ────────────────────────────────────────────────

@router.get("/batch", response_model=list[BatchConstraintOut])
async def list_batch(db: DB, current_user: CurrentUser):
    rows = await db.execute(
        select(CarrierBatchConstraint)
        .where(CarrierBatchConstraint.tenant_id == current_user.tenant_id)
        .order_by(CarrierBatchConstraint.warehouse, CarrierBatchConstraint.carrier)
    )
    return [BatchConstraintOut(id=r.id, warehouse=r.warehouse, carrier=r.carrier,
                               order_type=r.order_type, max_batch_allowed=r.max_batch_allowed)
            for r in rows.scalars()]


@router.post("/batch", response_model=BatchConstraintOut, status_code=201)
async def upsert_batch(body: BatchConstraintIn, db: DB, current_user: CurrentUser):
    existing = await db.execute(
        select(CarrierBatchConstraint).where(
            CarrierBatchConstraint.tenant_id == current_user.tenant_id,
            CarrierBatchConstraint.warehouse == body.warehouse.lower(),
            CarrierBatchConstraint.carrier == body.carrier.lower(),
            CarrierBatchConstraint.order_type == body.order_type.lower(),
        )
    )
    row = existing.scalar_one_or_none()
    if row:
        row.max_batch_allowed = body.max_batch_allowed
    else:
        row = CarrierBatchConstraint(
            tenant_id=current_user.tenant_id,
            warehouse=body.warehouse.lower(),
            carrier=body.carrier.lower(),
            order_type=body.order_type.lower(),
            max_batch_allowed=body.max_batch_allowed,
        )
        db.add(row)
    await db.commit()
    await db.refresh(row)
    return BatchConstraintOut(id=row.id, warehouse=row.warehouse, carrier=row.carrier,
                              order_type=row.order_type, max_batch_allowed=row.max_batch_allowed)


@router.delete("/batch/{row_id}", status_code=204)
async def delete_batch(row_id: int, db: DB, current_user: CurrentUser):
    existing = await db.execute(
        select(CarrierBatchConstraint).where(
            CarrierBatchConstraint.tenant_id == current_user.tenant_id,
            CarrierBatchConstraint.id == row_id,
        )
    )
    row = existing.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    await db.delete(row)
    await db.commit()


# ─── Hub penalty config ───────────────────────────────────────────────────────

@router.get("/hub-penalty", response_model=list[HubPenaltyOut])
async def list_hub_penalty(db: DB, current_user: CurrentUser):
    rows = await db.execute(
        select(HubPenaltyConfig)
        .where(HubPenaltyConfig.tenant_id == current_user.tenant_id)
        .order_by(HubPenaltyConfig.warehouse)
    )
    return [HubPenaltyOut(id=r.id, warehouse=r.warehouse,
                          max_free_hubs=r.max_free_hubs, penalty_per_extra=r.penalty_per_extra)
            for r in rows.scalars()]


@router.post("/hub-penalty", response_model=HubPenaltyOut, status_code=201)
async def upsert_hub_penalty(body: HubPenaltyIn, db: DB, current_user: CurrentUser):
    existing = await db.execute(
        select(HubPenaltyConfig).where(
            HubPenaltyConfig.tenant_id == current_user.tenant_id,
            HubPenaltyConfig.warehouse == body.warehouse.lower(),
        )
    )
    row = existing.scalar_one_or_none()
    if row:
        row.max_free_hubs = body.max_free_hubs
        row.penalty_per_extra = body.penalty_per_extra
    else:
        row = HubPenaltyConfig(
            tenant_id=current_user.tenant_id,
            warehouse=body.warehouse.lower(),
            max_free_hubs=body.max_free_hubs,
            penalty_per_extra=body.penalty_per_extra,
        )
        db.add(row)
    await db.commit()
    await db.refresh(row)
    return HubPenaltyOut(id=row.id, warehouse=row.warehouse,
                         max_free_hubs=row.max_free_hubs, penalty_per_extra=row.penalty_per_extra)


@router.delete("/hub-penalty/{warehouse}", status_code=204)
async def delete_hub_penalty(warehouse: str, db: DB, current_user: CurrentUser):
    existing = await db.execute(
        select(HubPenaltyConfig).where(
            HubPenaltyConfig.tenant_id == current_user.tenant_id,
            HubPenaltyConfig.warehouse == warehouse.lower(),
        )
    )
    row = existing.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    await db.delete(row)
    await db.commit()


# ─── Forecast split config ────────────────────────────────────────────────────

@router.get("/forecast-split", response_model=ForecastSplitOut | None)
async def get_forecast_split(db: DB, current_user: CurrentUser):
    row = (await db.execute(
        select(ForecastSplitConfig).where(ForecastSplitConfig.tenant_id == current_user.tenant_id)
    )).scalar_one_or_none()
    if not row:
        return None
    return ForecastSplitOut(**{f: getattr(row, f) for f in ForecastSplitIn.model_fields}, id=row.id)


@router.post("/forecast-split", response_model=ForecastSplitOut, status_code=201)
async def upsert_forecast_split(body: ForecastSplitIn, db: DB, current_user: CurrentUser):
    row = (await db.execute(
        select(ForecastSplitConfig).where(ForecastSplitConfig.tenant_id == current_user.tenant_id)
    )).scalar_one_or_none()
    if row:
        for field, val in body.model_dump().items():
            setattr(row, field, val)
    else:
        row = ForecastSplitConfig(tenant_id=current_user.tenant_id, **body.model_dump())
        db.add(row)
    await db.commit()
    await db.refresh(row)
    return ForecastSplitOut(**{f: getattr(row, f) for f in ForecastSplitIn.model_fields}, id=row.id)
