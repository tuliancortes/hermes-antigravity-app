"""
Data upload endpoints — Bucket 1 (reference) and Bucket 2 (forecast/demand).

Files are stored on the local filesystem under DATA_DIR (configurable via env).
In production, swap _save_file / _load_file to use boto3 S3.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, UploadFile, status
from sqlalchemy import select

from balun.api.deps import DB, CurrentUser
from balun.db.models import Bucket1File

router = APIRouter()

DATA_DIR = Path(os.getenv("DATA_DIR", "data/uploads")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)

BUCKET1_TABLES = {
    "carrier_rate",
    "carrier_zip_zone",
    "carrier_hubs",
    "products_weights",
    "historical_avg_weight",
}


def _tenant_dir(tenant_id: uuid.UUID) -> Path:
    d = DATA_DIR / str(tenant_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_parquet(df: pd.DataFrame, path: Path) -> None:
    # Cast object columns to string — avoids PyArrow type-inference errors on
    # mixed-type columns (e.g. zone column has both integers and strings).
    df = df.copy()
    for col in df.select_dtypes(include='object').columns:
        df[col] = df[col].where(df[col].isna(), df[col].astype(str))
    df.to_parquet(path, index=False)


def _load_parquet(path: str) -> pd.DataFrame:
    return pd.read_parquet(path)


# ─── Bucket 1: reference data ─────────────────────────────────────────────────

@router.post("/bucket1/{table_name}", status_code=200)
async def upload_bucket1(
    table_name: str,
    file: UploadFile,
    db: DB,
    current_user: CurrentUser,
):
    """Upload a Bucket-1 reference table (CSV or XLSX). Replaces any existing upload."""
    if table_name not in BUCKET1_TABLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown table '{table_name}'. Valid: {sorted(BUCKET1_TABLES)}",
        )

    content = await file.read()
    df = _parse_upload(content, file.filename, sheet_name=table_name)

    dest = _tenant_dir(current_user.tenant_id) / f"{table_name}.parquet"
    _save_parquet(df, dest)

    # Upsert registry record
    existing = await db.execute(
        select(Bucket1File).where(
            Bucket1File.tenant_id == current_user.tenant_id,
            Bucket1File.table_name == table_name,
        )
    )
    record = existing.scalar_one_or_none()
    if record:
        record.storage_path = str(dest)
        record.original_filename = file.filename
    else:
        record = Bucket1File(
            tenant_id=current_user.tenant_id,
            table_name=table_name,
            storage_path=str(dest),
            original_filename=file.filename,
        )
        db.add(record)

    await db.commit()
    return {"table": table_name, "rows": len(df), "path": str(dest)}


@router.get("/bucket1", status_code=200)
async def list_bucket1(db: DB, current_user: CurrentUser):
    """List uploaded Bucket-1 files for the current tenant."""
    result = await db.execute(
        select(Bucket1File).where(Bucket1File.tenant_id == current_user.tenant_id)
    )
    files = result.scalars().all()
    return [
        {
            "table_name": f.table_name,
            "original_filename": f.original_filename,
            "uploaded_at": f.uploaded_at.isoformat(),
        }
        for f in files
    ]


# ─── Bucket 2: forecast / demand ──────────────────────────────────────────────

@router.post("/bucket2/forecast", status_code=200)
async def upload_forecast(
    file: UploadFile,
    ship_month: str,
    db: DB,
    current_user: CurrentUser,
):
    """
    Upload a forecast file. Accepts:
      - Standard engine format (warehouse, zip, order_type, batch_indicator, quantity)
      - EMPRESA_EJEMPLO active-users format (zip, gb_active, boxy_active, icon_active)
        → auto-converted using the tenant's ForecastSplitConfig (falls back to defaults)
    Returns the storage path to pass to POST /runs.
    """
    content = await file.read()
    df = _parse_upload(content, file.filename, sheet_prefix="forecast")

    # Auto-detect and convert EMPRESA_EJEMPLO format
    cols = [c.strip().lower() for c in df.columns]
    if "gb_active" in cols:
        from sqlalchemy import select
        from balun.db.models import ForecastSplitConfig
        from balun.engine.forecast_converter import CustomFormatParams, convert_custom_format

        cfg = (await db.execute(
            select(ForecastSplitConfig).where(ForecastSplitConfig.tenant_id == current_user.tenant_id)
        )).scalar_one_or_none()

        split_params = CustomFormatParams(
            ship_month=ship_month,
            **(
                {
                    "type_a_pct": cfg.type_a_pct, "type_c_pct": cfg.type_c_pct, "type_e_pct": cfg.type_e_pct,
                    "seg_a_batch_pct": cfg.seg_a_batch_pct, "seg_b_batch_pct": cfg.seg_b_batch_pct, "seg_c_batch_pct": cfg.seg_c_batch_pct,
                    "warehouse_by_order_type": {
                        "type_a": cfg.type_a_wh, "type_b": cfg.type_b_wh,
                        "type_c": cfg.type_c_wh, "type_d": cfg.type_d_wh,
                        "type_e": cfg.type_e_wh, "type_f": cfg.type_f_wh,
                    },
                }
                if cfg else {}
            ),
        )
        df.columns = cols
        df = convert_custom_format(df, split_params)

    dest = _tenant_dir(current_user.tenant_id) / f"forecast_{ship_month}.parquet"
    _save_parquet(df, dest)

    return {
        "rows": len(df),
        "total_packages": int(df["quantity"].sum()) if "quantity" in df.columns else None,
        "storage_path": str(dest),
    }


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _parse_upload(
    content: bytes,
    filename: str | None,
    sheet_name: str | None = None,
    sheet_prefix: str | None = None,
) -> pd.DataFrame:
    """Parse CSV or XLSX bytes to DataFrame.

    For XLSX files:
      - sheet_name: try this exact sheet first
      - sheet_prefix: try first sheet whose name starts with this prefix (case-insensitive)
      - falls back to first non-empty sheet
    """
    import io
    fname = (filename or "").lower()
    try:
        if fname.endswith(".xlsx") or fname.endswith(".xls"):
            buf = io.BytesIO(content)
            xl = pd.ExcelFile(buf)
            # Try exact sheet name
            if sheet_name and sheet_name in xl.sheet_names:
                df = xl.parse(sheet_name)
                if not df.empty:
                    return df
            # Try sheet prefix match (e.g. "forecast" matches "Forecast 202603")
            if sheet_prefix:
                for sname in xl.sheet_names:
                    if sname.lower().startswith(sheet_prefix.lower()):
                        df = xl.parse(sname)
                        if not df.empty:
                            return df
            # Fall back: first non-empty sheet
            for sname in xl.sheet_names:
                df = xl.parse(sname)
                if not df.empty:
                    return df
            return pd.DataFrame()
        return pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not parse file: {exc}",
        )
