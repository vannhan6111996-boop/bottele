"""Upload .env len VPS va restart api+bot."""
from __future__ import annotations

import sys
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import ROOT, server_env_text, vps_host, vps_password

HOST = vps_host()


def main() -> None:
    pw = vps_password()
    if not pw:
        sys.exit("Thieu VPS_PASSWORD — them vao .env hoac $env:VPS_PASSWORD")
    env_body = server_env_text()
    if not env_body:
        sys.exit("Thieu .env local")

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=pw, timeout=60, banner_timeout=90, allow_agent=False, look_for_keys=False)
    sftp = c.open_sftp()
    with sftp.file("/opt/bottele/.env", "w") as f:
        f.write(env_body)
    sftp.close()
    _, o, e = c.exec_command(
        "cd /opt/bottele && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d api bot 2>&1 | tail -5",
        timeout=120,
    )
    sys.stdout.buffer.write(o.read())
    sys.stdout.buffer.write(e.read())
    c.close()
    print("OK: .env synced, api+bot restarted")


if __name__ == "__main__":
    main()
