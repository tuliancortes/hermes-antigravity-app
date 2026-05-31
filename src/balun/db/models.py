"""
SQLAlchemy ORM models — multi-tenant schema.
Every table that belongs to a tenant carries tenant_id.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Float, ForeignKey,
    Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Base(DeclarativeBase):
    pass


# ─── Tenant ──────────────────────────────────────────────────────────────────

class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    users: Mapped[list[User]] = relationship("User", back_populates="tenant")
    runs: Mapped[list[Run]] = relationship("Run", back_populates="tenant")


# ─── User ─────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="analyst")  # admin | analyst
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (UniqueConstraint("tenant_id", "email"),)

    tenant: Mapped[Tenant] = relationship("Tenant", back_populates="users")


# ─── Bucket 1 file registry ───────────────────────────────────────────────────

class Bucket1File(Base):
    """Tracks uploaded reference-data files per tenant."""
    __tablename__ = "bucket1_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    table_name: Mapped[str] = mapped_column(String(64), nullable=False)  # carrier_rate | carrier_zip_zone | …
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)  # local path or S3 key
    original_filename: Mapped[str] = mapped_column(String(256), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (UniqueConstraint("tenant_id", "table_name"),)


# ─── Bucket 3: carrier volume constraints ────────────────────────────────────

class CarrierVolumeConstraint(Base):
    __tablename__ = "carrier_volume_constraints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    carrier: Mapped[str] = mapped_column(String(64), nullable=False)
    volume_min: Mapped[float] = mapped_column(Float, default=0.0)
    volume_max: Mapped[float | None] = mapped_column(Float, nullable=True)

    __table_args__ = (UniqueConstraint("tenant_id", "carrier"),)


# ─── Bucket 3: carrier batch constraints ─────────────────────────────────────

class CarrierBatchConstraint(Base):
    __tablename__ = "carrier_batch_constraints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    warehouse: Mapped[str] = mapped_column(String(32), nullable=False)
    carrier: Mapped[str] = mapped_column(String(64), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    max_batch_allowed: Mapped[int] = mapped_column(Integer, default=99)

    __table_args__ = (UniqueConstraint("tenant_id", "warehouse", "carrier", "order_type"),)


# ─── Bucket 3: hub penalty config ────────────────────────────────────────────

class HubPenaltyConfig(Base):
    __tablename__ = "hub_penalty_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    warehouse: Mapped[str] = mapped_column(String(32), nullable=False)
    max_free_hubs: Mapped[int] = mapped_column(Integer, default=7)
    penalty_per_extra: Mapped[float] = mapped_column(Float, default=20_000.0)

    __table_args__ = (UniqueConstraint("tenant_id", "warehouse"),)


# ─── Forecast split config ────────────────────────────────────────────────────

class ForecastSplitConfig(Base):
    """Per-tenant parameters for converting active-user forecasts to demand by order type and batch."""
    __tablename__ = "forecast_split_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, unique=True)

    # Order-type split fractions (complement goes to the type_b/type_d/type_f variant)
    type_a_pct: Mapped[float] = mapped_column(Float, default=0.91)
    type_c_pct: Mapped[float] = mapped_column(Float, default=0.362)
    type_e_pct: Mapped[float] = mapped_column(Float, default=0.265)

    # Batch-1 fractions (remainder goes to batch 2)
    seg_a_batch_pct: Mapped[float] = mapped_column(Float, default=0.83)
    seg_b_batch_pct: Mapped[float] = mapped_column(Float, default=0.87)
    seg_c_batch_pct: Mapped[float] = mapped_column(Float, default=0.78)

    # Warehouse assignment per order type
    type_a_wh: Mapped[str] = mapped_column(String(32), default="wh_01")
    type_b_wh: Mapped[str] = mapped_column(String(32), default="wh_01")
    type_c_wh: Mapped[str] = mapped_column(String(32), default="wh_02")
    type_d_wh: Mapped[str] = mapped_column(String(32), default="wh_02")
    type_e_wh: Mapped[str] = mapped_column(String(32), default="wh_02")
    type_f_wh: Mapped[str] = mapped_column(String(32), default="wh_02")


# ─── Optimization runs ────────────────────────────────────────────────────────

class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)

    status: Mapped[str] = mapped_column(String(16), default="pending")
    # pending | running | done | failed

    # Run parameters (stored for reproducibility)
    ship_month: Mapped[str] = mapped_column(String(10), nullable=False)   # YYYY-MM-01
    demand_source: Mapped[str] = mapped_column(String(16), default="forecast")
    optimizer_iterations: Mapped[int] = mapped_column(Integer, default=20_000)
    forecast_storage_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Results stored as JSON blobs
    result_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    lot_assignments_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cost_history: Mapped[list | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    tenant: Mapped[Tenant] = relationship("Tenant", back_populates="runs")
