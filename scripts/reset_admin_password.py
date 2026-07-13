"""Reset admin password on VPS."""
from __future__ import annotations

import base64
import os
import sys

import paramiko

HOST = os.environ.get("VPS_HOST", "")
USER = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ADMIN_USER", "admin")
NEW_PASS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("ADMIN_PASS", "")

PY = f"""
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

B64 = base64.b64encode(PY.encode()).decode()
CMD = f"echo {B64} | base64 -d | docker exec -i bottele-api-1 python"


def main() -> None:
    pw = os.environ.get("VPS_PASSWORD", "")
    if not pw or not HOST or not NEW_PASS:
        sys.exit("Set VPS_PASSWORD, VPS_HOST va NEW_PASS (arg 2 hoac ADMIN_PASS)")

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=pw, timeout=30, allow_agent=False, look_for_keys=False)
    _, o, e = c.exec_command(CMD, timeout=60)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    code = o.channel.recv_exit_status()
    c.close()
    print(out.strip() or err.strip())
    if code != 0 or "PASSWORD_RESET_OK" not in out:
        sys.exit(1)
    print(f"OK: {USER} updated")


if __name__ == "__main__":
    main()
