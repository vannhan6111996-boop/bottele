"""Cập nhật lịch khung giờ cho mọi chiến dịch group post — không đổi status."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import vps_host, vps_password

SLOTS = ["09:00", "11:00", "14:00", "17:00", "19:00", "21:00"]
SLOTS_JSON = json.dumps(SLOTS, ensure_ascii=False)


def run(client: paramiko.SSHClient, cmd: str) -> tuple[int, str, str]:
    _, stdout, stderr = client.exec_command(cmd, timeout=120)
    out = stdout.read().decode()
    err = stderr.read().decode()
    return stdout.channel.recv_exit_status(), out, err


def main() -> None:
    pw = vps_password()
    if not pw:
        sys.exit("Thieu VPS_PASSWORD")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        vps_host(),
        username="root",
        password=pw,
        timeout=60,
        banner_timeout=120,
        allow_agent=False,
        look_for_keys=False,
    )

    base = (
        "cd /opt/bottele && docker compose -f docker-compose.yml "
        "-f docker-compose.prod.yml exec -T postgres "
        "psql -U bottele -d bottele"
    )

    print("=== Truoc cap nhat ===")
    code, out, err = run(
        client,
        f'{base} -c "SELECT id, title, status, schedule_mode, schedule_slots, daily_limit FROM group_post_campaigns ORDER BY id;"',
    )
    print(out or err)
    if code != 0:
        sys.exit(1)

    escaped = SLOTS_JSON.replace("'", "''")
    update_sql = (
        "UPDATE group_post_campaigns SET "
        "schedule_mode = 'slots', "
        f"schedule_slots = '{escaped}', "
        "daily_limit = 6, "
        "updated_at = NOW();"
    )
    code, out, err = run(client, f'{base} -c "{update_sql}"')
    if code != 0:
        print(err or out)
        sys.exit(1)

    print("=== Sau cap nhat (status giu nguyen, khong bat chien dich) ===")
    code, out, err = run(
        client,
        f'{base} -c "SELECT id, title, status, schedule_mode, schedule_slots, daily_limit FROM group_post_campaigns ORDER BY id;"',
    )
    print(out or err)
    client.close()
    print(f"Da cap nhat {SLOTS}")


if __name__ == "__main__":
    main()
