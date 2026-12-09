"""Lookup зарегистрированного продукта в project_registry (план 011-3)."""

from __future__ import annotations

import logging
import urllib.error
import urllib.parse
import urllib.request

from app.settings import settings

log = logging.getLogger(__name__)


class ProjectRegistryError(Exception):
    def __init__(self, message: str, *, code: str = "registry") -> None:
        super().__init__(message)
        self.code = code  # missing | unreachable | registry


def ensure_registered(git_url: str) -> dict:
    """
    GET /v1/projects/by-url. Если REQUIRE_PROJECT_REGISTRY=false — no-op {}.
    """
    if not settings.require_project_registry:
        log.warning("project_registry check skipped")
        return {}

    base = settings.project_registry_url.rstrip("/")
    token = settings.project_registry_api_key.strip() or settings.api_key.strip()
    if not base:
        raise ProjectRegistryError("PROJECT_REGISTRY_URL empty", code="registry")

    q = urllib.parse.urlencode({"git_url": git_url})
    url = f"{base}/v1/projects/by-url?{q}"
    req = urllib.request.Request(
        url,
        headers={
            "X-Api-Key": token,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            import json

            data = json.loads(resp.read().decode("utf-8"))
            log.info(
                "project_registry ok slug=%s mirror=%s",
                data.get("slug"),
                data.get("gitea_mirror"),
            )
            return data
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ProjectRegistryError(
                f"git_url not registered in project_registry: {git_url}",
                code="missing",
            ) from exc
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise ProjectRegistryError(
            f"project_registry HTTP {exc.code}: {detail}",
            code="registry",
        ) from exc
    except urllib.error.URLError as exc:
        raise ProjectRegistryError(
            f"project_registry unreachable: {exc}",
            code="unreachable",
        ) from exc
