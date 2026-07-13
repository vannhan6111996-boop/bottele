import os
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    os.environ["VPS_HOST"],
    username="root",
    password=os.environ["VPS_PASSWORD"],
    timeout=60,
    banner_timeout=120,
    allow_agent=False,
    look_for_keys=False,
)
for cmd in [
    "docker exec bottele-api-1 test -f /app/app/api/routers/ws.py && echo WS_FILE_OK || echo WS_FILE_MISSING",
    "docker exec bottele-api-1 grep ws /app/app/api/main.py",
    "docker exec bottele-api-1 python -c 'from app.api.main import app; print([r.path for r in app.routes if \"ws\" in getattr(r,\"path\",\"\")])'",
]:
    _, o, _ = c.exec_command(cmd)
    print(o.read().decode())
c.close()
