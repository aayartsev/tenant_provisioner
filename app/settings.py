from pydantic import field_validator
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

    # URL db_creator из Job в cloud (короткое имя Service в том же ns тоже ок)
    db_creator_url: str = "http://db-creator.cloud.svc.cluster.local:8080"
    db_creator_secret_name: str = "db-creator-config"
    db_creator_secret_key: str = "api-key"

    curl_image: str = "docker.io/curlimages/curl:8.5.0"
    job_timeout_seconds: int = 600

    # true — не создавать Job (только реестр/409). false — Job → db_creator.
    pipeline_stub: bool = False

    # Gate odpm.json до сборки (011-1 / 34). false — только lab-отладка Job без продукта.
    odpm_contract_check: bool = True
    # Разрешить git_url=file:///… или абсолютный путь (smoke/lab).
    allow_local_product_path: bool = False
    git_ssh_key_file: str = ""
    odpm_contract_timeout_seconds: int = 60

    # Вариант X (011-2): create → workflow_dispatch в служебном репо Gitea.
    # true — после gate dispatch + статус building (ready только после БД / волны 2).
    # false — прежний путь Job→db_creator (или PIPELINE_STUB).
    gitea_actions_dispatch: bool = False
    gitea_api_url: str = "http://gitea.platform.svc.cluster.local:80"
    gitea_token: str = ""
    gitea_actions_repo: str = "platform/tenant-ops"
    gitea_actions_workflow: str = "create-tenant.yml"
    gitea_actions_ref: str = "main"

    # Lookup в project_registry до create (011-3). false — lab без реестра.
    require_project_registry: bool = True
    project_registry_url: str = "http://project-registry.platform.svc.cluster.local:8080"
    project_registry_api_key: str = ""

    # Whitelist metadata: model.field (решение 28)
    metadata_whitelist: str = (
        "res.company.name,res.company.phone,res.company.email,res.company.company_registry"
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, v: object) -> object:
        if not isinstance(v, str):
            return v
        if v.startswith("postgres://"):
            return "postgresql+asyncpg://" + v[len("postgres://") :]
        if v.startswith("postgresql://") and "+asyncpg" not in v:
            return "postgresql+asyncpg://" + v[len("postgresql://") :]
        return v


settings = Settings()
