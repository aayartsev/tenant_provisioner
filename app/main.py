import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_api_key
from app.db import get_session, init_db
from app.metadata_whitelist import validate_metadata
from app.odpm_contract import OdpmContractError, ensure_odpm_json
from app.pipeline import complete_tenant, get_tenant, run_create
from app.project_registry import ProjectRegistryError, ensure_registered
from app.schemas import TenantComplete, TenantCreate, TenantOut

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("tenant_provisioner")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    log.info("db ready")
    yield


app = FastAPI(
    title="tenant_provisioner",
    version="0.1.0",
    description="Create Odoo tenants in cloud (plan 011). In-cluster API, X-Api-Key.",
    lifespan=lifespan,
)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/v1/tenants",
    response_model=TenantOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
async def create_tenant(
    body: TenantCreate,
    session: AsyncSession = Depends(get_session),
) -> TenantOut:
    existing = await get_tenant(session, body.tenant_name)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"tenant already exists: {body.tenant_name}",
        )
    try:
        validate_metadata(body.metadata)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        card = await asyncio.to_thread(ensure_registered, body.git_url)
    except ProjectRegistryError as exc:
        code = status.HTTP_400_BAD_REQUEST if exc.code == "missing" else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=code, detail=str(exc)) from exc

    # 011-3/83: явный git_ref побеждает; пустой → default_git_ref из карточки реестра
    if not (body.git_ref or "").strip():
        from_card = (card.get("default_git_ref") or "").strip() if isinstance(card, dict) else ""
        body.git_ref = from_card or "main"
        log.info("git_ref from project_registry default_git_ref=%s", body.git_ref)

    try:
        await asyncio.to_thread(ensure_odpm_json, body.git_url, body.git_ref)
    except OdpmContractError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    project_slug = ""
    if isinstance(card, dict):
        project_slug = (card.get("slug") or "").strip()
    row = await run_create(session, body, project_slug=project_slug)
    if row.status == "failed":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=row.error or "create failed",
        )
    return TenantOut.model_validate(row)


@app.get(
    "/v1/tenants/{tenant_name}",
    response_model=TenantOut,
    dependencies=[Depends(require_api_key)],
)
async def read_tenant(
    tenant_name: str,
    session: AsyncSession = Depends(get_session),
) -> TenantOut:
    row = await get_tenant(session, tenant_name.strip().lower())
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not found")
    return TenantOut.model_validate(row)


@app.post(
    "/v1/tenants/{tenant_name}/complete",
    response_model=TenantOut,
    dependencies=[Depends(require_api_key)],
)
async def complete_tenant_endpoint(
    tenant_name: str,
    body: TenantComplete,
    session: AsyncSession = Depends(get_session),
) -> TenantOut:
    """Финал цепочки Actions: ready/failed + image (план 011 волна 2)."""
    try:
        row = await complete_tenant(session, tenant_name.strip().lower(), body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not found")
    return TenantOut.model_validate(row)
