"""
Dispatch workflow create-tenant в служебном репо Gitea (план 011-2, вариант X).
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from app.settings import settings

log = logging.getLogger(__name__)


class GiteaActionsError(Exception):
    pass


def dispatch_create_tenant(
    *,
    tenant_name: str,
    git_url: str,
    git_ref: str,
) -> str:
    """
    POST workflow_dispatch. Возвращает краткую ссылку/описание run (best-effort).
    Если GITEA_ACTIONS_DISPATCH=false — no-op, возвращает "".
    """
    if not settings.gitea_actions_dispatch:
        log.info("gitea actions dispatch disabled")
        return ""

    base = settings.gitea_api_url.rstrip("/")
    token = settings.gitea_token.strip()
    repo = settings.gitea_actions_repo.strip()  # owner/name
    workflow = settings.gitea_actions_workflow.strip()
    if not token or not repo or "/" not in repo:
        raise GiteaActionsError("Gitea Actions не настроен (token/repo)")

    owner, name = repo.split("/", 1)
    url = f"{base}/api/v1/repos/{owner}/{name}/actions/workflows/{workflow}/dispatches"
    body = {
        "ref": settings.gitea_actions_ref,
        "inputs": {
            "tenant_name": tenant_name,
            "git_url": git_url,
            "git_ref": git_ref or "main",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"token {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            # Gitea часто 204
            log.info("workflow_dispatch ok status=%s repo=%s tenant=%s", resp.status, repo, tenant_name)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise GiteaActionsError(f"dispatch HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GiteaActionsError(f"dispatch unreachable: {exc}") from exc

    return f"{base}/{repo}/actions"
