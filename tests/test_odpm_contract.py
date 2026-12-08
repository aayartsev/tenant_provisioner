import json
from pathlib import Path

import pytest

from app.odpm_contract import OdpmContractError, check_local_dir, ensure_odpm_json
from app.settings import settings


def test_check_local_ok(tmp_path: Path):
    (tmp_path / "odpm.json").write_text(json.dumps({"name": "x"}), encoding="utf-8")
    check_local_dir(tmp_path)


def test_check_local_missing(tmp_path: Path):
    with pytest.raises(OdpmContractError, match="odpm.json missing"):
        check_local_dir(tmp_path)


def test_check_local_bad_json(tmp_path: Path):
    (tmp_path / "odpm.json").write_text("{", encoding="utf-8")
    with pytest.raises(OdpmContractError, match="not valid JSON"):
        check_local_dir(tmp_path)


def test_ensure_local_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    (tmp_path / "odpm.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(settings, "odpm_contract_check", True)
    monkeypatch.setattr(settings, "allow_local_product_path", True)
    ensure_odpm_json(str(tmp_path), "HEAD")


def test_ensure_skip(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "odpm_contract_check", False)
    ensure_odpm_json("https://example.com/missing.git", "main")
