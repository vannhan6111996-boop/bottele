"""Kiem tra sau deploy: trang thai container, log api, va schema da migrate."""
from __future__ import annotations

import sys
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import vps_host, vps_password

REMOTE_SCRIPT = r"""
set -uo pipefail
cd /opt/bottele
DC="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
echo "=== CONTAINERS ==="
$DC ps
echo "=== API LOG (tail 30) ==="
$DC logs --tail 30 api 2>&1 | tail -30
echo "=== DB SCHEMA / DATA ==="
cat > /tmp/_verify.sql <<'SQL'
SELECT 'telegram_accounts=' || count(*) FROM telegram_accounts;
SELECT 'group_post_blocks=' || count(*) FROM group_post_blocks;
SELECT 'group_post_campaigns=' || count(*) FROM group_post_campaigns;
SELECT 'pgm_account_id_col=' || count(*) FROM information_schema.columns WHERE table_name='posted_group_messages' AND column_name='account_id';
SELECT 'pgm_block_id_col=' || count(*) FROM information_schema.columns WHERE table_name='posted_group_messages' AND column_name='block_id';
SELECT 'blocks_without_campaign=' || count(*) FROM group_post_blocks b LEFT JOIN group_post_campaigns c ON c.id=b.campaign_id WHERE c.id IS NULL;
SQL
$DC exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At' < /tmp/_verify.sql
rm -f /tmp/_verify.sql
echo "=== DONE ==="
"""


def _quote(script: str) -> str:
    return "'" + script.replace("'", "'\"'\"'") + "'"


def main() -> None:
    pw = vps_password()
    if not pw:
        sys.exit("Thieu VPS_PASSWORD")
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(vps_host(), username="root", password=pw, timeout=60, banner_timeout=120, allow_agent=False, look_for_keys=False)
    _, o, e = c.exec_command("bash -lc " + _quote(REMOTE_SCRIPT), timeout=300)
    o.channel.settimeout(300)
    status = o.channel.recv_exit_status()
    sys.stdout.write(o.read().decode(errors="replace"))
    err = e.read().decode(errors="replace")
    if err.strip():
        sys.stderr.write("\n[stderr]\n" + err)
    c.close()
    sys.exit(status)


if __name__ == "__main__":
    main()
