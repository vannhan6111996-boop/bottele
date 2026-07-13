"""Create or update admin on VPS via docker exec."""
from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from vps_config import vps_host, vps_password  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("password")
    parser.add_argument("--role", default="admin")
    args = parser.parse_args()

    pw = vps_password()
    if not pw:
        sys.exit("Thieu VPS_PASSWORD trong .env")

    py = f"""
import asyncio
from sqlalchemy import select
from app.core.db import async_session
from app.models import Admin
from app.core.security import hash_password

async def main():
    async with async_session() as s:
        r = await s.execute(select(Admin).where(Admin.username == {args.username!r}))
        admin = r.scalar_one_or_none()
        if admin:
            admin.password_hash = hash_password({args.password!r})
            admin.role = {args.role!r}
            print("UPDATED")
        else:
            s.add(Admin(username={args.username!r}, password_hash=hash_password({args.password!r}), role={args.role!r}))
            print("CREATED")
        await s.commit()

asyncio.run(main())
""".strip()

    b64 = base64.b64encode(py.encode()).decode()
    cmd = f"echo {b64} | base64 -d | docker exec -i bottele-api-1 python"

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(vps_host(), username="root", password=pw, timeout=30, allow_agent=False, look_for_keys=False)
    _, o, e = c.exec_command(cmd, timeout=60)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    code = o.channel.recv_exit_status()
    c.close()
    print(out.strip() or err.strip())
    if code != 0:
        sys.exit(1)
    print(f"OK: {args.username} role={args.role}")


if __name__ == "__main__":
    main()
