"""
Проверка контракта odpm.json до сборки (план 011-1, решения 34/37).
Не выполняет bake — только доступ к git и наличие валидного JSON в корне.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.settings import settings

log = logging.getLogger(__name__)


class OdpmContractError(Exception):
    """Нарушение контракта продукта или недоступный git."""

    def __init__(self, message: str, *, code: str = "contract") -> None:
        super().__init__(message)
        self.code = code  # contract | inaccessible


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    key = settings.git_ssh_key_file.strip()
    if key:
        env["GIT_SSH_COMMAND"] = f"ssh -i {key} -o StrictHostKeyChecking=accept-new"
    else:
        env.setdefault("GIT_SSH_COMMAND", "ssh -o StrictHostKeyChecking=accept-new")
    return env


def check_local_dir(product_dir: Path) -> None:
    path = product_dir / "odpm.json"
    if not path.is_file():
        raise OdpmContractError(
            f"contract: odpm.json missing at repo root ({product_dir})",
            code="contract",
        )
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise OdpmContractError(
            "contract: odpm.json is not valid JSON",
            code="contract",
        ) from exc


def ensure_odpm_json(git_url: str, git_ref: str) -> None:
    """Проверяет odpm.json. При odpm_contract_check=false — no-op."""
    if not settings.odpm_contract_check:
        log.warning("odpm contract check skipped (ODPM_CONTRACT_CHECK=false)")
        return

    git_url = git_url.strip()
    git_ref = (git_ref or "HEAD").strip()
    if not git_url:
        raise OdpmContractError("contract: empty git_url", code="contract")

    if git_url.startswith("file://"):
        if not settings.allow_local_product_path:
            raise OdpmContractError(
                "local product path is not allowed (ALLOW_LOCAL_PRODUCT_PATH)",
                code="contract",
            )
        check_local_dir(Path(git_url.removeprefix("file://")))
        return

    if git_url.startswith("/") and settings.allow_local_product_path:
        check_local_dir(Path(git_url))
        return

    if not shutil.which("git"):
        raise OdpmContractError(
            "git not found in orchestrator image",
            code="inaccessible",
        )

    tmp = Path(tempfile.mkdtemp(prefix="odpm-contract-"))
    try:
        dest = tmp / "src"
        env = _git_env()
        timeout = settings.odpm_contract_timeout_seconds
        clone = subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", git_ref, git_url, str(dest)],
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
            check=False,
        )
        if clone.returncode != 0:
            clone = subprocess.run(
                ["git", "clone", "--depth", "1", git_url, str(dest)],
                capture_output=True,
                text=True,
                env=env,
                timeout=timeout,
                check=False,
            )
            if clone.returncode != 0:
                log.error("git clone failed: %s", clone.stderr.strip())
                raise OdpmContractError(
                    f"repository inaccessible: {git_url}",
                    code="inaccessible",
                )
            if git_ref not in ("", "HEAD"):
                co = subprocess.run(
                    ["git", "-C", str(dest), "checkout", git_ref],
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=timeout,
                    check=False,
                )
                if co.returncode != 0:
                    raise OdpmContractError(
                        f"ref inaccessible: {git_ref} in {git_url}",
                        code="inaccessible",
                    )
        check_local_dir(dest)
        log.info("odpm contract ok git=%s@%s", git_url, git_ref)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
