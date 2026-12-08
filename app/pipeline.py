"""
Цепочка create (план 011).
Прямого HTTP из platform к db_creator нет — только Job в namespace cloud (решение 20).
"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.k8s_jobs import create_db_creator_job, wait_job
from app.models import Tenant, TenantStatus
from app.schemas import TenantCreate
from app.settings import settings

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
        # Контракт odpm.json уже проверен в API до run_create (011-1).
        # 4c / Kaniko — следующий шаг волны 2 (пакет odpm/cloud).
        log.info("build stub tenant=%s git=%s@%s", body.tenant_name, body.git_url, body.git_ref)

        row.status = TenantStatus.provisioning.value
        await session.commit()

        if settings.pipeline_stub:
            log.info(
                "provision stub tenant=%s module=%s metadata=%s",
                body.tenant_name,
                body.module,
                len(body.metadata),
            )
        else:
            job = create_db_creator_job(body.tenant_name)
            wait_job(job)
            # provision -i / SQL / Ingress — следующие шаги волны 2
            log.info(
                "db_creator OK tenant=%s module=%s metadata=%s",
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
