import os
import sys

import paramiko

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
cmds = [
    "docker ps -a",
    "test -f /opt/bottele/.env && echo ENV_OK || echo ENV_MISSING",
    "df -h /",
    "free -m",
]
for cmd in cmds:
    _, o, _ = c.exec_command(cmd)
    sys.stdout.buffer.write(f"\n=== {cmd}\n".encode())
    sys.stdout.buffer.write(o.read())
c.close()
