"""
Seed the database with the pilot tenant and an admin user.

Usage:
    python scripts/seed.py

Env vars (optional — uses defaults if absent):
    DATABASE_URL   postgresql+asyncpg://balun:balun@localhost:5432/balun
    SEED_EMAIL     admin@empresa-ejemplo.com
    SEED_PASSWORD  changeme123
"""
from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
load_dotenv()

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from balun.db.models import (
    Base, CarrierBatchConstraint, CarrierVolumeConstraint,
    ForecastSplitConfig, HubPenaltyConfig, Tenant, User,
)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://balun:balun@localhost:5432/balun")
SEED_EMAIL = os.getenv("SEED_EMAIL", "admin@empresa-ejemplo.com")
SEED_PASSWORD = os.getenv("SEED_PASSWORD", "changeme123")
TENANT_NAME = os.getenv("TENANT_NAME", "EMPRESA_EJEMPLO")

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def main():
    engine = create_async_engine(DATABASE_URL, echo=True)

    # Create all tables (idempotent via checkfirst)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with Session() as db:
        # Tenant
        existing_tenant = (await db.execute(
            select(Tenant).where(Tenant.name == TENANT_NAME)
        )).scalar_one_or_none()

        if existing_tenant:
            tenant = existing_tenant
            print(f"Tenant '{TENANT_NAME}' already exists: {tenant.id}")
        else:
            tenant = Tenant(name=TENANT_NAME)
            db.add(tenant)
            await db.flush()
            print(f"Created tenant '{TENANT_NAME}': {tenant.id}")

        # Admin user
        existing_user = (await db.execute(
            select(User).where(User.tenant_id == tenant.id, User.email == SEED_EMAIL)
        )).scalar_one_or_none()

        if existing_user:
            print(f"Admin user '{SEED_EMAIL}' already exists")
        else:
            user = User(
                tenant_id=tenant.id,
                email=SEED_EMAIL,
                password_hash=_pwd.hash(SEED_PASSWORD),
                role="admin",
            )
            db.add(user)
            print(f"Created admin user '{SEED_EMAIL}'")

        # Pilot carrier volume constraints
        pilot_volumes = [
            {"carrier": "carrier_a",  "volume_min": 500_000, "volume_max": None},
            {"carrier": "carrier_b",  "volume_min": 200_000, "volume_max": None},
            {"carrier": "carrier_c",  "volume_min": 0,       "volume_max": None},
            {"carrier": "carrier_d", "volume_min": 0, "volume_max": None},
        ]
        for cv in pilot_volumes:
            existing = (await db.execute(
                select(CarrierVolumeConstraint).where(
                    CarrierVolumeConstraint.tenant_id == tenant.id,
                    CarrierVolumeConstraint.carrier == cv["carrier"],
                )
            )).scalar_one_or_none()
            if not existing:
                db.add(CarrierVolumeConstraint(tenant_id=tenant.id, **cv))

        # Pilot batch constraints
        pilot_batches = [
            {"warehouse": "wh_01", "carrier": "carrier_a", "order_type": "type_a", "max_batch_allowed": 99},
            {"warehouse": "wh_01", "carrier": "carrier_b", "order_type": "type_a", "max_batch_allowed": 1},
            {"warehouse": "wh_01", "carrier": "carrier_c", "order_type": "type_a", "max_batch_allowed": 1},
            {"warehouse": "wh_01", "carrier": "carrier_a", "order_type": "type_b", "max_batch_allowed": 99},
            {"warehouse": "wh_01", "carrier": "carrier_b", "order_type": "type_b", "max_batch_allowed": 1},
            {"warehouse": "wh_01", "carrier": "carrier_c", "order_type": "type_b", "max_batch_allowed": 1},
        ]
        for cb in pilot_batches:
            existing = (await db.execute(
                select(CarrierBatchConstraint).where(
                    CarrierBatchConstraint.tenant_id == tenant.id,
                    CarrierBatchConstraint.warehouse == cb["warehouse"],
                    CarrierBatchConstraint.carrier == cb["carrier"],
                    CarrierBatchConstraint.order_type == cb["order_type"],
                )
            )).scalar_one_or_none()
            if not existing:
                db.add(CarrierBatchConstraint(tenant_id=tenant.id, **cb))

        # Hub penalty config
        existing_hub = (await db.execute(
            select(HubPenaltyConfig).where(
                HubPenaltyConfig.tenant_id == tenant.id,
                HubPenaltyConfig.warehouse == "wh_01",
            )
        )).scalar_one_or_none()
        if not existing_hub:
            db.add(HubPenaltyConfig(
                tenant_id=tenant.id,
                warehouse="wh_01",
                max_free_hubs=5,
                penalty_per_extra=10_000.0,
            ))

        # Forecast split config
        existing_split = (await db.execute(
            select(ForecastSplitConfig).where(ForecastSplitConfig.tenant_id == tenant.id)
        )).scalar_one_or_none()
        if not existing_split:
            db.add(ForecastSplitConfig(tenant_id=tenant.id))

        await db.commit()
        print("\nSeed complete.")
        print(f"  Tenant:  {TENANT_NAME}  ({tenant.id})")
        print(f"  Login:   {SEED_EMAIL}  /  {SEED_PASSWORD}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
