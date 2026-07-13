"""Khoi dong stack + dat mat khau admin tren VPS."""
from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.request

import paramiko

HOST = os.environ.get("VPS_HOST", "")
USER = os.environ.get("ADMIN_USER", "admin")
NEW_PASS = os.environ.get("ADMIN_PASS", "")
SITE_URL = "https://" + os.environ.get("SITE_DOMAIN", "your-domain.example")


def ssh_connect(pw: str) -> paramiko.SSHClient:
    last: Exception | None = None
    for attempt in range(5):
        for user in ("root", "ssh"):
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            try:
                c.connect(
                    HOST,
                    username=user,
                    password=pw,
                    timeout=60,
                    banner_timeout=120,
                    auth_timeout=60,
                    allow_agent=False,
                    look_for_keys=False,
                )
                return c
            except Exception as exc:
                last = exc
                c.close()
        time.sleep(3 * (attempt + 1))
    raise SystemExit(f"SSH that bai: {last}")


def ssh_run(c: paramiko.SSHClient, cmd: str, timeout: int = 300) -> tuple[int, str]:
    _, o, e = c.exec_command(cmd, timeout=timeout)
    o.channel.settimeout(timeout)
    status = o.channel.recv_exit_status()
    out = (o.read() + e.read()).decode("utf-8", "replace")
    return status, out


def reset_cmd() -> str:
    py = f"""
import asyncio
from sqlalchemy import select
from app.core.db import async_session
from app.models import Admin
from app.core.security import hash_password

async def main():
    async with async_session() as s:
        r = await s.execute(select(Admin).where(Admin.username == {USER!r}))
        admin = r.scalar_one_or_none()
        if not admin:
            print("USER_NOT_FOUND")
            return
        admin.password_hash = hash_password({NEW_PASS!r})
        await s.commit()
        print("PASSWORD_RESET_OK")

asyncio.run(main())
""".strip()
    b64 = base64.b64encode(py.encode()).decode()
    return f"echo {b64} | base64 -d | docker exec -i bottele-api-1 python"


def test_login() -> bool:
    body = json.dumps({"username": USER, "password": NEW_PASS}).encode()
    req = urllib.request.Request(
        f"{SITE_URL}/api/auth/login",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return resp.status == 200
    except Exception:
        return False


def main() -> None:
    pw = os.environ.get("VPS_PASSWORD", "")
    if not pw or not HOST or not NEW_PASS:
        sys.exit("Thieu VPS_PASSWORD / VPS_HOST / ADMIN_PASS")

    c = ssh_connect(pw)
    try:
        print("Docker:")
        _, out = ssh_run(c, "docker ps -a --format '{{.Names}} {{.Status}}' 2>&1 | head -10")
        print(out.strip())

        print("Khoi dong stack...")
        _, out = ssh_run(
            c,
            "cd /opt/bottele && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d 2>&1 | tail -10",
            timeout=300,
        )
        print(out.strip())

        for i in range(12):
            code, out = ssh_run(c, "curl -fsS http://127.0.0.1:3113/health 2>/dev/null || true", timeout=15)
            if "ok" in out:
                print("API OK")
                break
            time.sleep(5)

        print("Dat mat khau...")
        _, out = ssh_run(c, reset_cmd(), timeout=60)
        print(out.strip())
        if "PASSWORD_RESET_OK" not in out:
            sys.exit("Doi mat khau that bai")
    finally:
        c.close()

    if test_login():
        print("OK: login HTTPS thanh cong")
    else:
        print(f"Site chua truy cap duoc tu internet — thu {SITE_URL} tren may ban")


if __name__ == "__main__":
    main()
