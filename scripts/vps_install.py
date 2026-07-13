import os
import sys
import time

import paramiko

LOG = "/opt/bottele/install.log"
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    os.environ["VPS_HOST"],
    username="root",
    password=os.environ["VPS_PASSWORD"],
    timeout=30,
    allow_agent=False,
    look_for_keys=False,
)

cmd = (
    f"cd /opt/bottele && "
    f"nohup docker compose -f docker-compose.yml -f docker-compose.prod.yml "
    f"up -d --build > {LOG} 2>&1 & echo STARTED"
)
_, o, _ = c.exec_command(cmd)
print(o.read().decode())

print("Waiting for build (up to 20 min)...")
for i in range(120):
    time.sleep(10)
    _, o, _ = c.exec_command(f"tail -5 {LOG} 2>/dev/null")
    tail = o.read().decode("utf-8", "replace").strip()
    _, o2, _ = c.exec_command("docker ps --format '{{.Names}} {{.Status}}' 2>/dev/null")
    ps = o2.read().decode("utf-8", "replace").strip()
    print(f"[{i*10}s] ps={ps or 'none'} | log={tail[-80:] if tail else '...'}")
    if "bottele-api" in ps or "Error" in tail or "error" in tail.lower():
        if "bottele-api" in ps or "failed" in tail.lower():
            break

_, o, _ = c.exec_command(f"tail -30 {LOG}")
sys.stdout.buffer.write(b"\n=== LOG ===\n")
sys.stdout.buffer.write(o.read())
_, o, _ = c.exec_command(
    "cd /opt/bottele && docker compose -f docker-compose.yml -f docker-compose.prod.yml ps"
)
sys.stdout.buffer.write(o.read())
c.close()
