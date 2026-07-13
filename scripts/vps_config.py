"""VPS SSH config: bien moi truong > file .env o thu muc goc."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HOST = "your.vps.ip.address"
DEFAULT_DOMAIN = "your-domain.example"


def _dotenv() -> dict[str, str]:
    path = ROOT / ".env"
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip()
    return out


def vps_host() -> str:
    return _dotenv().get("VPS_HOST") or os.environ.get("VPS_HOST") or DEFAULT_HOST


def vps_password() -> str:
    return _dotenv().get("VPS_PASSWORD") or os.environ.get("VPS_PASSWORD", "")


def site_domain() -> str:
    return _dotenv().get("SITE_DOMAIN") or os.environ.get("SITE_DOMAIN") or DEFAULT_DOMAIN


def site_url() -> str:
    return f"https://{site_domain()}"


def admin_user() -> str:
    return _dotenv().get("ADMIN_USER") or os.environ.get("ADMIN_USER", "admin")


def admin_pass() -> str:
    return _dotenv().get("ADMIN_PASS") or os.environ.get("ADMIN_PASS", "")


DEPLOY_ONLY_KEYS = frozenset({"VPS_HOST", "VPS_PASSWORD"})


def server_env_text() -> str:
    """`.env` for VPS: bo bien chi dung khi deploy tu may local."""
    path = ROOT / ".env"
    if not path.is_file():
        return ""
    lines: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key in DEPLOY_ONLY_KEYS:
                continue
        lines.append(line)
    return "\n".join(lines) + ("\n" if lines else "")
