"""
Цепочка create (план 011). Сейчас — каркас: статусы в реестре.
Полная реализация волны 2: Job в cloud → db_creator, 4c/Kaniko, provision, SQL, Ingress.
Прямого HTTP из platform к db_creator нет — только Job в namespace cloud (решение 20).
"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant, TenantStatus
from app.schemas import TenantCreate

log = logging.getLogger(__name__)


async def run_create(session: AsyncSession, body: TenantCreate) -> Tenant:
    host = f"{body.tenant_name}.cloud.platform.local"
    row = Tenant(
        tenant_name=body.tenant_name,
        status=TenantStatus.queued.value,
        git_url=body.git_url,
        git_ref=body.git_ref,
        module=body.module,
        host=host,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)

    try:
        row.status = TenantStatus.building.value
        await session.commit()
        # TODO wave2: Job/dispatch сборки odpm → Kaniko → registry
        log.info("build stub tenant=%s git=%s@%s", body.tenant_name, body.git_url, body.git_ref)

        row.status = TenantStatus.provisioning.value
        await session.commit()
        # TODO wave2: Job в cloud → POST db_creator; provision -i module; SQL metadata; deploy
        log.info(
            "provision stub tenant=%s module=%s metadata=%s",
            body.tenant_name,
            body.module,
            len(body.metadata),
        )

        row.status = TenantStatus.ready.value
        row.error = ""
        await session.commit()
    except Exception as exc:  # noqa: BLE001 — фиксируем в реестре
        log.exception("create failed tenant=%s", body.tenant_name)
        row.status = TenantStatus.failed.value
        row.error = str(exc)
        await session.commit()

    await session.refresh(row)
    return row


async def get_tenant(session: AsyncSession, tenant_name: str) -> Tenant | None:
    return await session.scalar(select(Tenant).where(Tenant.tenant_name == tenant_name))
