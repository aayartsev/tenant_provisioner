"""Job в namespace cloud → вызов db_creator (план 011, решение 20)."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from string import Template
from typing import Any

import yaml
from kubernetes import client, config
from kubernetes.client.rest import ApiException

from app.settings import settings

log = logging.getLogger(__name__)

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def _render_template(filename: str, **kwargs: str) -> str:
    tpl = Template((_TEMPLATES_DIR / filename).read_text(encoding="utf-8"))
    return tpl.substitute(**kwargs)


def _render_call_db_creator_script(tenant_name: str, dbc_url: str, body_json: str) -> str:
    return _render_template(
        "call_db_creator.sh",
        tenant_name=tenant_name,
        dbc_url=dbc_url,
        body_json=body_json,
    )


def _render_db_creator_job(
    *,
    name: str,
    namespace: str,
    tenant_name: str,
    curl_image: str,
    secret_name: str,
    secret_key: str,
    script: str,
) -> dict[str, Any]:
    rendered = _render_template(
        "db_creator_job.yaml",
        name=name,
        namespace=namespace,
        tenant_name=tenant_name,
        curl_image=curl_image,
        secret_name=secret_name,
        secret_key=secret_key,
    )
    job: dict[str, Any] = yaml.safe_load(rendered)
    job["spec"]["template"]["spec"]["containers"][0]["args"] = [script]
    return job


def _batch() -> client.BatchV1Api:
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()
    return client.BatchV1Api()


def _core() -> client.CoreV1Api:
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()
    return client.CoreV1Api()


def job_name_for(tenant_name: str) -> str:
    # DNS-1123: ≤63, lowercase
    base = f"tp-dbc-{tenant_name}"[:63].rstrip("-")
    return base


def create_db_creator_job(tenant_name: str) -> str:
    """Создаёт Job в cloud: POST db_creator /api/v1/tenants. Возвращает имя Job."""
    ns = settings.cloud_namespace
    name = job_name_for(tenant_name)
    batch = _batch()

    try:
        batch.delete_namespaced_job(
            name=name,
            namespace=ns,
            propagation_policy="Background",
        )
        # дождаться исчезновения, иначе Conflict
        for _ in range(60):
            try:
                batch.read_namespaced_job(name=name, namespace=ns)
                time.sleep(1)
            except ApiException as exc:
                if exc.status == 404:
                    break
                raise
    except ApiException as exc:
        if exc.status != 404:
            raise

    dbc_url = settings.db_creator_url.rstrip("/")
    body_json = '{"subdomain":"%s"}' % tenant_name.replace('"', "")
    script = _render_call_db_creator_script(tenant_name, dbc_url, body_json)
    job = _render_db_creator_job(
        name=name,
        namespace=ns,
        tenant_name=tenant_name,
        curl_image=settings.curl_image,
        secret_name=settings.db_creator_secret_name,
        secret_key=settings.db_creator_secret_key,
        script=script,
    )

    batch.create_namespaced_job(namespace=ns, body=job)
    log.info("created Job %s/%s for tenant=%s", ns, name, tenant_name)
    return name


def wait_job(name: str, timeout_s: int | None = None) -> None:
    """Ждёт Complete; при Failed/таймауте — исключение с хвостом лога."""
    ns = settings.cloud_namespace
    timeout_s = timeout_s or settings.job_timeout_seconds
    batch = _batch()
    core = _core()
    deadline = time.time() + timeout_s

    while time.time() < deadline:
        job = batch.read_namespaced_job(name=name, namespace=ns)
        status = job.status
        if status and status.succeeded and status.succeeded >= 1:
            log.info("Job %s/%s Complete", ns, name)
            return
        if status and status.failed and status.failed >= 1:
            raise RuntimeError(_job_fail_message(core, ns, name, "failed"))
        time.sleep(2)

    raise RuntimeError(_job_fail_message(core, ns, name, f"timeout {timeout_s}s"))


def _job_fail_message(core: client.CoreV1Api, ns: str, name: str, why: str) -> str:
    logs = ""
    try:
        pods = core.list_namespaced_pod(ns, label_selector=f"job-name={name}")
        if pods.items:
            pod = pods.items[0].metadata.name
            logs = core.read_namespaced_pod_log(pod, ns, tail_lines=80)
    except Exception as exc:  # noqa: BLE001
        logs = f"(no logs: {exc})"
    return f"Job {ns}/{name} {why}\n{logs}"
