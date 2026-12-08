from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Общий api-key для in-cluster вызовов (план 011, решение 25)
    api_key: str = "change-me"

    # Реестр тенантов на pg-platform (решение 30). Пример:
    # postgresql+asyncpg://user:pass@pg-platform-rw.platform.svc:5432/tenant_provisioner
    database_url: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/tenant_provisioner"

    cloud_namespace: str = "cloud"
    platform_namespace: str = "platform"
    db_creator_url: str = "http://db-creator.cloud.svc.cluster.local:8080"
    db_creator_api_key: str = ""

    # Whitelist metadata: model.field (решение 28)
    metadata_whitelist: str = (
        "res.company.name,res.company.phone,res.company.email,res.company.company_registry"
    )


settings = Settings()
