# tenant_provisioner

Оркестратор создания тенантов Odoo в контуре `cloud` (план 011 платформы `kube`).

- API **только in-cluster**, заголовок `X-Api-Key`
- Реестр тенантов → **409** если `tenant_name` уже есть (БД на `pg-platform`)
- До create: проверка **`odpm.json`** в корне `git_url`@`git_ref` (011-1); иначе **400**
- Цепочка create (волна 2): сборка образа → Job в `cloud` → `db_creator` → provision `-i <module>` → SQL metadata → Ingress  
  Сейчас после gate: Job → `db_creator`; 4c/SQL/Ingress ещё stub

## Локально

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL="sqlite+aiosqlite:///:memory:"   # для быстрых тестов см. ниже
pytest
uvicorn app.main:app --reload --port 8080
```

Для реального Postgres:

```bash
export DATABASE_URL="postgresql+asyncpg://USER:PASS@HOST:5432/tenant_provisioner"
export API_KEY="secret"
```

## API

```http
POST /v1/tenants
X-Api-Key: secret
Content-Type: application/json

{
  "tenant_name": "193000000",
  "git_url": "https://gitlab.com/owner/repo.git",
  "git_ref": "17.0",
  "module": "setup_all",
  "metadata": [
    {"model": "res.company", "field": "name", "value": "ООО Пример"},
    {"model": "res.company", "field": "company_registry", "value": "193000000"},
    {"model": "res.company", "field": "phone", "value": "+375..."},
    {"model": "res.company", "field": "email", "value": "a@b.c"}
  ]
}
```

`GET /v1/tenants/{tenant_name}` — статус.  
`GET /healthz` — без ключа.

Whitelist metadata по умолчанию: `res.company.name|phone|email|company_registry` (env `METADATA_WHITELIST`).

## Образ в lab k3s

Из репозитория `kube` (после вашего `git commit`/`push` в этот репо):

```bash
bash scripts/build-tenant-provisioner-image.sh
```

## Коммиты

Правки в рабочей копии делает агент/разработка; **push/commit в remote — оператор** (по договорённости).
