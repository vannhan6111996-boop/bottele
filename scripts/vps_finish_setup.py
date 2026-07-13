"""Sync .env (server-safe) + tao admin + kiem tra health tren VPS."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import admin_pass, admin_user, server_env_text, site_domain, vps_host, vps_password

ADMIN_USER = admin_user()
ADMIN_PASS = admin_pass()


def main() -> None:
    pw = vps_password()
    host = vps_host()
    env_body = server_env_text()
    if not pw or not env_body:
        sys.exit("Thieu .env local")

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username="root", password=pw, timeout=60, allow_agent=False, look_for_keys=False)

    sftp = c.open_sftp()
    with sftp.file("/opt/bottele/.env", "w") as f:
        f.write(env_body)
    sftp.close()

    cmds = [
        "cd /opt/bottele && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d 2>&1 | tail -8",
        f"""docker exec bottele-api-1 python -c "
import urllib.request, json
req = urllib.request.Request(
    'http://127.0.0.1:3113/api/auth/setup',
    data=json.dumps({{'username': '{ADMIN_USER}', 'password': '{ADMIN_PASS}'}}).encode(),
    headers={{'Content-Type': 'application/json'}},
    method='POST',
)
try:
    urllib.request.urlopen(req, timeout=30)
    print('ADMIN_CREATED')
except Exception as e:
    print('ADMIN_SKIP', e)
" """,
        "curl -fsS http://127.0.0.1/health",
        f"curl -fsSk https://{site_domain()}/health",
        "cd /opt/bottele && docker compose -f docker-compose.yml -f docker-compose.prod.yml ps",
    ]
    for cmd in cmds:
        print(f"\n=== {cmd[:72]}...")
        _, o, e = c.exec_command(cmd, timeout=180)
        out = (o.read() + e.read()).decode("utf-8", "replace")
        sys.stdout.buffer.write(out.encode("utf-8", "replace"))
        if not out.endswith("\n"):
            print()

    c.close()
    print("\nDONE")


if __name__ == "__main__":
    main()
