"""
Celery task: run_optimization
  1. Load run record + constraints from DB
  2. Load Bucket-1 reference data from disk
  3. Load Bucket-2 forecast from disk
  4. Call run_optimizer()
  5. Save result summary to DB + lot_assignments to disk
"""
from __future__ import annotations

import asyncio
import logging
import math
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def _clean(obj):
    """Recursively replace NaN/Inf with None so the dict is safe to store as JSON."""
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj

from balun.workers.celery_app import celery

logger = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("DATA_DIR", "data/uploads")).resolve()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://balun:balun@localhost:5432/balun")


def _sync(coro):
    """Run an async function from sync Celery task."""
    return asyncio.get_event_loop().run_until_complete(coro)


@celery.task(name="run_optimization", bind=True, max_retries=0)
def run_optimization(self, run_id: str):
    logger.info("Starting optimization run %s", run_id)
    asyncio.run(_async_run(run_id))


async def _async_run(run_id: str):
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy import select

    from balun.db.models import (
        Bucket1File, CarrierBatchConstraint,
        CarrierVolumeConstraint, ForecastSplitConfig, HubPenaltyConfig, Run,
    )
    from balun.engine.models import OptimizerInputs, OptimizerParams, EngineConfig
    from balun.engine.optimizer import run_optimizer

    engine = create_async_engine(DATABASE_URL, echo=False)
    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with Session() as db:
        # 1. Load run record
        result = await db.execute(select(Run).where(Run.id == uuid.UUID(run_id)))
        run = result.scalar_one_or_none()
        if not run:
            logger.error("Run %s not found", run_id)
            return

        # Mark as running
        run.status = "running"
        run.started_at = datetime.now(timezone.utc)
        await db.commit()

        try:
            tenant_id = run.tenant_id
            tenant_dir = DATA_DIR / str(tenant_id)

            # 2. Load Bucket-1 reference files
            def _load(table: str) -> pd.DataFrame:
                path = tenant_dir / f"{table}.parquet"
                if path.exists():
                    return pd.read_parquet(path)
                return pd.DataFrame()

            carrier_rate = _load("carrier_rate")
            carrier_zip_zone = _load("carrier_zip_zone")
            carrier_hubs = _load("carrier_hubs")
            products_weights = _load("products_weights")
            historical_avg_weight = _load("historical_avg_weight")

            if carrier_rate.empty or carrier_zip_zone.empty:
                raise ValueError("Bucket-1 data missing: upload carrier_rate and carrier_zip_zone first")

            # 3. Load forecast / demand
            forecast = demand = None
            if run.demand_source == "forecast":
                fpath = run.forecast_storage_path
                if not fpath or not Path(fpath).exists():
                    # Fall back to latest forecast for this tenant
                    candidates = sorted(tenant_dir.glob("forecast_*.parquet"), reverse=True)
                    if not candidates:
                        raise ValueError("No forecast file found. Upload a Bucket-2 forecast first.")
                    fpath = str(candidates[0])
                forecast = pd.read_parquet(fpath)
            else:
                dpath = run.forecast_storage_path
                if not dpath or not Path(dpath).exists():
                    candidates = sorted(tenant_dir.glob("forecast_*.parquet"), reverse=True)
                    if not candidates:
                        raise ValueError("No demand file found. Upload a Bucket-2 actual file first.")
                    dpath = str(candidates[0])
                demand = pd.read_parquet(dpath)

            # 4. Load constraints from DB
            cvc_rows = (await db.execute(
                select(CarrierVolumeConstraint)
                .where(CarrierVolumeConstraint.tenant_id == tenant_id)
            )).scalars().all()
            carrier_volume_constraints = pd.DataFrame([
                {"carrier": r.carrier, "volume_min": r.volume_min, "volume_max": r.volume_max or float("inf")}
                for r in cvc_rows
            ])

            cbc_rows = (await db.execute(
                select(CarrierBatchConstraint)
                .where(CarrierBatchConstraint.tenant_id == tenant_id)
            )).scalars().all()
            carrier_batch_constraints = pd.DataFrame([
                {"warehouse": r.warehouse, "carrier": r.carrier,
                 "order_type": r.order_type, "max_batch_allowed": r.max_batch_allowed}
                for r in cbc_rows
            ])

            hpc_rows = (await db.execute(
                select(HubPenaltyConfig)
                .where(HubPenaltyConfig.tenant_id == tenant_id)
            )).scalars().all()
            hub_penalty_config = pd.DataFrame([
                {"warehouse": r.warehouse, "max_free_hubs": r.max_free_hubs,
                 "penalty_per_extra": r.penalty_per_extra}
                for r in hpc_rows
            ])

            # 5a. Demand breakdown for reporting (warehouse / order_type / batch)
            fsc = (await db.execute(
                select(ForecastSplitConfig).where(ForecastSplitConfig.tenant_id == tenant_id)
            )).scalar_one_or_none()

            B1_PCT_BY_ORDER_TYPE = {}
            if fsc:
                B1_PCT_BY_ORDER_TYPE = {
                    "type_a": fsc.seg_a_batch_pct * 100,   "type_b": fsc.seg_a_batch_pct * 100,
                    "type_c": fsc.seg_b_batch_pct * 100, "type_d": fsc.seg_b_batch_pct * 100,
                    "type_e": fsc.seg_c_batch_pct * 100, "type_f": fsc.seg_c_batch_pct * 100,
                }

            raw_demand_df = forecast if forecast is not None else demand
            demand_breakdown = []
            if raw_demand_df is not None and not raw_demand_df.empty:
                rd = raw_demand_df.copy()
                rd.columns = rd.columns.str.strip().str.lower()
                grp_cols = [c for c in ["warehouse", "order_type", "batch_indicator"] if c in rd.columns]
                if grp_cols and "quantity" in rd.columns:
                    bd = rd.groupby(grp_cols, as_index=False)["quantity"].sum()
                    bd = bd.rename(columns={"quantity": "packages"})
                    bd["warehouse"] = bd["warehouse"].str.lower()
                    bd["order_type"] = bd["order_type"].str.lower()
                    total_pkgs = bd["packages"].sum()
                    bd["pct_of_total"] = (bd["packages"] / total_pkgs * 100).round(2)
                    ot_totals = bd.groupby("order_type")["packages"].transform("sum")
                    bd["pct_of_order_type"] = (bd["packages"] / ot_totals * 100).round(2)
                    bd["expected_b1_pct"] = bd["order_type"].map(B1_PCT_BY_ORDER_TYPE)
                    demand_breakdown = bd.to_dict(orient="records")

            # 5b. Build engine inputs and run
            inputs = OptimizerInputs(
                carrier_rate=carrier_rate,
                carrier_zip_zone=carrier_zip_zone,
                carrier_hubs=carrier_hubs,
                demand=demand if demand is not None and not demand.empty else None,
                forecast=forecast if forecast is not None and not forecast.empty else None,
                products_weights=products_weights if not products_weights.empty else None,
                historical_avg_weight=historical_avg_weight if not historical_avg_weight.empty else None,
                carrier_volume_constraints=carrier_volume_constraints,
                carrier_batch_constraints=carrier_batch_constraints,
                hub_penalty_config=hub_penalty_config,
            )
            params = OptimizerParams(
                demand_source=run.demand_source,
                ship_month=run.ship_month,
            )
            engine_config = EngineConfig.from_env()
            engine_config.max_iterations = run.optimizer_iterations

            engine_result = run_optimizer(inputs, params, engine_config=engine_config)

            # 6. Persist results
            lot_path = tenant_dir / f"lot_assignments_{run_id}.parquet"
            engine_result.lot_assignments.to_parquet(lot_path, index=False)

            # Replace inf values — JSON (and PostgreSQL) don't support Infinity
            cv_report = (
                engine_result.carrier_volume_report
                .replace([float("inf"), float("-inf")], None)
                .to_dict(orient="records")
            )

            run.status = "done"
            run.finished_at = datetime.now(timezone.utc)
            run.lot_assignments_path = str(lot_path)
            run.cost_history = engine_result.cost_history.tolist()
            run.result_summary = _clean({
                **engine_result.to_summary_dict(),
                "improvement_pct": engine_result.run_metadata.get("improvement_pct", 0.0),
                "carrier_volume_report": cv_report,
                "demand_breakdown": demand_breakdown,
            })

        except Exception as exc:
            logger.exception("Run %s failed: %s", run_id, exc)
            run.status = "failed"
            run.finished_at = datetime.now(timezone.utc)
            run.error_message = str(exc)

        await db.commit()

    await engine.dispose()
    logger.info("Run %s finished with status=%s", run_id, run.status)
