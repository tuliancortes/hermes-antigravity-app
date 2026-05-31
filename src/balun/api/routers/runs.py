"""
Run lifecycle endpoints:
  POST /runs          → create run record + dispatch Celery task
  GET  /runs          → list runs for the tenant
  GET  /runs/{id}     → run status
  GET  /runs/{id}/result → full result (lot assignments, cost history, …)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from balun.api.deps import DB, CurrentUser
from balun.api.schemas.runs import RunCreateRequest, RunResultOut, RunStatusOut
from balun.db.models import Run

router = APIRouter()


@router.post("", response_model=RunStatusOut, status_code=202)
async def create_run(body: RunCreateRequest, db: DB, current_user: CurrentUser):
    run = Run(
        tenant_id=current_user.tenant_id,
        created_by=current_user.id,
        ship_month=body.ship_month,
        demand_source=body.demand_source,
        optimizer_iterations=body.optimizer_iterations,
        forecast_storage_path=body.forecast_filename,
        status="pending",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # Dispatch Celery task (import here to avoid circular at module load)
    from balun.workers.tasks import run_optimization
    run_optimization.delay(str(run.id))

    return _to_status(run)


@router.get("", response_model=list[RunStatusOut])
async def list_runs(db: DB, current_user: CurrentUser):
    result = await db.execute(
        select(Run)
        .where(Run.tenant_id == current_user.tenant_id)
        .order_by(Run.created_at.desc())
        .limit(50)
    )
    return [_to_status(r) for r in result.scalars()]


@router.get("/{run_id}", response_model=RunStatusOut)
async def get_run_status(run_id: str, db: DB, current_user: CurrentUser):
    run = await _get_run(run_id, current_user, db)
    return _to_status(run)


@router.get("/{run_id}/result", response_model=RunResultOut)
async def get_run_result(run_id: str, db: DB, current_user: CurrentUser):
    run = await _get_run(run_id, current_user, db)
    if run.status != "done":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Run is not done yet (status={run.status})",
        )

    summary = run.result_summary or {}
    lot_assignments = None
    if run.lot_assignments_path:
        try:
            import pandas as pd
            df = pd.read_parquet(run.lot_assignments_path)
            # Send first 1000 rows to the UI; frontend can request CSV export for full data
            lot_assignments = df.head(1000).to_dict(orient="records")
        except Exception:
            lot_assignments = None

    return RunResultOut(
        id=str(run.id),
        status=run.status,
        total_cost=summary.get("total_cost"),
        base_cost=summary.get("base_cost"),
        hub_penalty_total=summary.get("hub_penalty_total"),
        savings_vs_greedy=summary.get("savings_vs_greedy"),
        cost_per_package=summary.get("cost_per_package"),
        total_packages=summary.get("total_packages"),
        improvement_pct=summary.get("improvement_pct"),
        carrier_volume_report=summary.get("carrier_volume_report"),
        lot_assignments=lot_assignments,
        cost_history=run.cost_history,
        demand_breakdown=summary.get("demand_breakdown"),
    )


@router.get("/{run_id}/lot-assignments/download")
async def download_lot_assignments(run_id: str, db: DB, current_user: CurrentUser):
    """Return full lot-assignments CSV as a streaming response."""
    from fastapi.responses import StreamingResponse
    import io
    import pandas as pd

    run = await _get_run(run_id, current_user, db)
    if run.status != "done" or not run.lot_assignments_path:
        raise HTTPException(status_code=400, detail="Result not available")

    df = pd.read_parquet(run.lot_assignments_path)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=lot_assignments_{run_id[:8]}.csv"},
    )


# ─── Helpers ──────────────────────────────────────────────────────────────────

async def _get_run(run_id: str, current_user, db) -> Run:
    result = await db.execute(
        select(Run).where(
            Run.id == uuid.UUID(run_id),
            Run.tenant_id == current_user.tenant_id,
        )
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return run


def _to_status(run: Run) -> RunStatusOut:
    return RunStatusOut(
        id=str(run.id),
        status=run.status,
        ship_month=run.ship_month,
        demand_source=run.demand_source,
        optimizer_iterations=run.optimizer_iterations,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        error_message=run.error_message,
        result_summary=run.result_summary,
    )
