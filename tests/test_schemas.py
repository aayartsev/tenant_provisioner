import pytest
from pydantic import ValidationError

from app.metadata_whitelist import validate_metadata
from app.schemas import MetadataItem, TenantCreate


def test_tenant_name_ok():
    t = TenantCreate(
        tenant_name="123456789",
        git_url="https://example.com/o.git",
        git_ref="17.0",
        module="setup_all",
    )
    assert t.tenant_name == "123456789"


def test_tenant_name_bad():
    with pytest.raises(ValidationError):
        TenantCreate(
            tenant_name="-bad",
            git_url="https://example.com/o.git",
            git_ref="17.0",
            module="setup_all",
        )


def test_metadata_whitelist():
    validate_metadata(
        [MetadataItem(model="res.company", field="company_registry", value="123")]
    )
    with pytest.raises(ValueError, match="whitelist"):
        validate_metadata([MetadataItem(model="res.users", field="login", value="x")])
