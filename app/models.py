import enum
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TenantStatus(str, enum.Enum):
    queued = "queued"
    building = "building"
    provisioning = "provisioning"
    ready = "ready"
    failed = "failed"


class Tenant(Base):
    """Реестр тенантов — источник 409 (план 011, решения 27/30)."""

    __tablename__ = "tenants"

    tenant_name: Mapped[str] = mapped_column(String(63), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default=TenantStatus.queued.value)
    git_url: Mapped[str] = mapped_column(Text, default="")
    git_ref: Mapped[str] = mapped_column(String(256), default="")
    module: Mapped[str] = mapped_column(String(128), default="")
    image: Mapped[str] = mapped_column(Text, default="")
    host: Mapped[str] = mapped_column(String(253), default="")
    actions_url: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
