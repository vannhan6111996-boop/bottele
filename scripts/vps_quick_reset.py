import os
import sys
import time

import paramiko

HOST = os.environ.get("VPS_HOST", "")
PASS = os.environ.get("VPS_PASSWORD", "")
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "")
if not HOST or not PASS or not ADMIN_PASS:
    sys.exit("Thieu VPS_HOST / VPS_PASSWORD / ADMIN_PASS trong moi truong")
RESET = (
    "cd /opt/bottele && "
    "docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d api && "
    "sleep 8 && "
    "docker exec bottele-api-1 python -c \""
    "import asyncio; from sqlalchemy import select; "
    "from app.core.db import async_session; from app.models import Admin; "
    "from app.core.security import hash_password; "
    "async def m():\n"
    " async with async_session() as s:\n"
    f"  r=await s.execute(select(Admin).where(Admin.username=={ADMIN_USER!r}))\n"
    f"  a=r.scalar_one(); a.password_hash=hash_password({ADMIN_PASS!r}); await s.commit(); print('OK')\n"
    "asyncio.run(m())\" > /tmp/pwreset.log 2>&1; cat /tmp/pwreset.log"
)

for i in range(3):
    try:
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(HOST, username="root", password=PASS, timeout=90, banner_timeout=120, allow_agent=False, look_for_keys=False)
        _, o, e = c.exec_command(RESET, timeout=300)
        print(o.read().decode("utf-8", "replace"))
        print(e.read().decode("utf-8", "replace"))
        print("exit", o.channel.recv_exit_status())
        c.close()
        sys.exit(0)
    except Exception as exc:
        print(f"attempt {i+1} fail:", exc)
        time.sleep(5)
sys.exit(1)
