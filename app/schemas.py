import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

# DNS label / tenant_name (план 011, решение 8)
_TENANT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


class MetadataItem(BaseModel):
    """Контракт model / field / value (решения 9, 21, 28)."""

    model: str = Field(..., examples=["res.company"])
    field: str = Field(..., examples=["name"])
    value: Any


class TenantCreate(BaseModel):
    tenant_name: str
    git_url: str
    git_ref: str = Field(
        default="",
        description="Ветка/тег/commit. Пусто → default_git_ref из project_registry (011-3/83)",
    )
    module: str = Field(
        ...,
        description="Odoo module name for -i (request parameter, not hardcoded)",
    )
    metadata: list[MetadataItem] = Field(default_factory=list)

    @field_validator("tenant_name")
    @classmethod
    def validate_tenant_name(cls, v: str) -> str:
        v = v.strip().lower()
        if not _TENANT_RE.match(v):
            raise ValueError(
                "tenant_name: only [a-z0-9_-], must start with alphanumeric, ≤63 (DNS-label)"
            )
        return v


class TenantOut(BaseModel):
    tenant_name: str
    status: str
    git_url: str = ""
    git_ref: str = ""
    module: str = ""
    image: str = ""
    host: str = ""
    actions_url: str = ""
    error: str = ""

    model_config = {"from_attributes": True}


class TenantComplete(BaseModel):
    """Callback из Gitea Actions finalize (волна 2)."""

    status: str  # ready | failed
    image: str | None = None
    error: str = ""
