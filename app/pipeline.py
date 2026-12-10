"""
Цепочка create (план 011 / 011-2 / волна 2).
Вариант X: реестр → workflow_dispatch → building; ready/failed — callback /complete из Actions.
Запасной путь без Actions: Job в cloud → db_creator (решение 20), не HTTP из platform.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.gitea_actions import GiteaActionsError, dispatch_create_tenant
from app.k8s_jobs import create_db_creator_job, wait_job
from app.models import Tenant, TenantStatus
from app.schemas import TenantComplete, TenantCreate
from app.settings import settings

log = logging.getLogger(__name__)


async def run_create(
    session: AsyncSession,
    body: TenantCreate,
    *,
    project_slug: str = "",
) -> Tenant:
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

        if settings.gitea_actions_dispatch:
            # 011-2 вариант X: bake→db→provision→SQL→Ingress в Actions; ready — /complete.
            actions_url = await _dispatch(body, project_slug=project_slug)
            row.actions_url = actions_url or row.actions_url
            row.error = ""
            await session.commit()
            log.info(
                "actions dispatched tenant=%s url=%s",
                body.tenant_name,
                row.actions_url or "(none)",
            )
            await session.refresh(row)
            return row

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


async def _dispatch(body: TenantCreate, *, project_slug: str = "") -> str:
    meta = [
        {"model": m.model, "field": m.field, "value": m.value}
        for m in (body.metadata or [])
    ]
    try:
        return dispatch_create_tenant(
            tenant_name=body.tenant_name,
            git_url=body.git_url,
            git_ref=body.git_ref,
            module=body.module,
            metadata_json=json.dumps(meta, ensure_ascii=False),
            project_slug=project_slug,
            op="create",
        )
    except GiteaActionsError:
        raise


async def complete_tenant(
    session: AsyncSession,
    tenant_name: str,
    body: TenantComplete,
) -> Tenant | None:
    """Callback из Actions finalize: status ready|failed (+ image/error)."""
    row = await get_tenant(session, tenant_name)
    if row is None:
        return None
    status = (body.status or "").strip().lower()
    if status not in (TenantStatus.ready.value, TenantStatus.failed.value):
        raise ValueError(f"status must be ready|failed, got {status!r}")
    row.status = status
    if body.image is not None:
        row.image = body.image
    row.error = body.error or ""
    await session.commit()
    await session.refresh(row)
    log.info("complete tenant=%s status=%s image=%s", tenant_name, row.status, row.image or "")
    return row


async def get_tenant(session: AsyncSession, tenant_name: str) -> Tenant | None:
    return await session.scalar(select(Tenant).where(Tenant.tenant_name == tenant_name))
