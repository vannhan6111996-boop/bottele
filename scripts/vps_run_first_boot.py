"""Upload deploy scripts (LF) va chay first-boot tren VPS."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import paramiko

HOST = os.environ.get("VPS_HOST", "")
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [
    "deploy/vps-bootstrap.sh",
    "deploy/install-on-vps.sh",
    "deploy/first-boot.sh",
    "deploy/vps-reset-password.sh",
]


def main() -> None:
    pw = os.environ.get("VPS_PASSWORD", "")
    if not pw:
        sys.exit("Thieu VPS_PASSWORD")

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=pw, timeout=60, banner_timeout=90, allow_agent=False, look_for_keys=False)
    sftp = c.open_sftp()
    for rel in SCRIPTS:
        data = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
        remote = f"/opt/bottele/{rel}"
        with sftp.file(remote, "wb") as f:
            f.write(data)
    sftp.close()

    _, o, e = c.exec_command("chmod +x /opt/bottele/deploy/*.sh && bash /opt/bottele/deploy/first-boot.sh", timeout=900)
    o.channel.settimeout(900)
    status = o.channel.recv_exit_status()
    out = (o.read() + e.read()).decode("utf-8", "replace")
    print(out)
    c.close()
    if status != 0:
        sys.exit(status)
    print("DONE")


if __name__ == "__main__":
    main()
