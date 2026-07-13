"""Sao luu database Postgres tren VPS truoc khi deploy/migration.

Chay pg_dump ben trong container `postgres` (dung chinh bien moi truong cua
container nen khong can biet user/db cu the), nen gzip va luu vao
/opt/bottele/backups/db-<timestamp>.sql.gz tren VPS. Kiem tra file > 0 byte.
"""
from __future__ import annotations

import sys
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import vps_host, vps_password

REMOTE = "/opt/bottele"

REMOTE_SCRIPT = r"""
set -euo pipefail
cd /opt/bottele
mkdir -p backups
TS=$(date +%Y%m%d-%H%M%S)
OUT="backups/db-$TS.sql.gz"
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T postgres \
  sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$OUT"
SIZE=$(stat -c %s "$OUT")
echo "BACKUP_FILE=$OUT"
echo "BACKUP_SIZE=$SIZE"
test "$SIZE" -gt 100
echo "BACKUP_OK"
"""


def main() -> None:
    pw = vps_password()
    if not pw:
        sys.exit("Thieu VPS_PASSWORD — them vao .env hoac $env:VPS_PASSWORD")

    host = vps_host()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username="root", password=pw, timeout=60, banner_timeout=120, allow_agent=False, look_for_keys=False)

    _, o, e = c.exec_command("bash -lc " + _quote(REMOTE_SCRIPT), timeout=600)
    o.channel.settimeout(600)
    status = o.channel.recv_exit_status()
    out = o.read().decode(errors="replace")
    err = e.read().decode(errors="replace")
    c.close()

    sys.stdout.write(out)
    if err.strip():
        sys.stderr.write(err)
    if status != 0 or "BACKUP_OK" not in out:
        sys.exit(f"Backup that bai (exit={status}).")
    print("Sao luu DB thanh cong.")


def _quote(script: str) -> str:
    # single-quote the whole script safely for `bash -lc '...'`
    return "'" + script.replace("'", "'\"'\"'") + "'"


if __name__ == "__main__":
    main()
