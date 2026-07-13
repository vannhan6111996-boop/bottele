"""Đảm bảo VPS chạy ổn + tạo admin nếu chưa có. Không ghi mật khẩu SSH vào file."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

import paramiko

HOST = os.environ.get("VPS_HOST", "")
REMOTE = "/opt/bottele"
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "")
SITE_URL = "https://" + os.environ.get("SITE_DOMAIN", "your-domain.example")


def http_json(url: str, data: dict | None = None, method: str = "GET") -> dict:
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"} if body else {},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def ensure_admin() -> None:
    status = http_json(f"{SITE_URL}/api/auth/setup-status")
    if not status.get("setup_required"):
        print("Admin da ton tai — bo qua tao moi")
        return
    try:
        http_json(
            f"{SITE_URL}/api/auth/setup",
            {"username": ADMIN_USER, "password": ADMIN_PASS},
            method="POST",
        )
        print(f"Da tao admin: {ADMIN_USER}")
    except urllib.error.HTTPError as exc:
        print("Setup failed:", exc.read().decode())
        raise


def ensure_containers() -> None:
    pw = os.environ.get("VPS_PASSWORD", "")
    if not pw:
        print("SKIP ssh (khong co VPS_PASSWORD)")
        return
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=pw, timeout=30, allow_agent=False, look_for_keys=False)
    cmd = (
        f"cd {REMOTE} && docker compose -f docker-compose.yml -f docker-compose.prod.yml "
        "up -d --remove-orphans 2>&1 | tail -5"
    )
    _, o, _ = c.exec_command(cmd)
    sys.stdout.buffer.write(o.read())
    c.close()


def main() -> None:
    ensure_containers()
    health = http_json(f"{SITE_URL}/health")
    print("Health:", health)
    ensure_admin()
    print(f"OK: {SITE_URL}")


if __name__ == "__main__":
    main()
