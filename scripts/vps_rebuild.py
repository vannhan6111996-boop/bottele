"""Upload code + rebuild api/admin tren VPS."""
from __future__ import annotations

import sys
import tarfile
import tempfile
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import ROOT, vps_host, vps_password

HOST = vps_host()
REMOTE = "/opt/bottele"
EXCLUDE = {".git", "node_modules", "__pycache__", ".cursor", "agent-transcripts", "assets", "dist", ".venv", "venv"}


def tarball() -> Path:
    tmp = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
    tmp.close()
    p = Path(tmp.name)
    with tarfile.open(p, "w:gz") as tar:
        for item in ROOT.rglob("*"):
            if not item.is_file():
                continue
            rel = item.relative_to(ROOT)
            if any(part in EXCLUDE for part in rel.parts):
                continue
            tar.add(item, arcname=rel.as_posix())
    return p


def lf_upload(sftp: paramiko.SFTPClient, rel: str) -> None:
    data = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
    with sftp.file(f"{REMOTE}/{rel}", "wb") as f:
        f.write(data)


def main() -> None:
    pw = vps_password()
    if not pw:
        sys.exit("Thieu VPS_PASSWORD — them vao .env hoac $env:VPS_PASSWORD")

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=pw, timeout=60, banner_timeout=120, allow_agent=False, look_for_keys=False)

    tar = tarball()
    sftp = c.open_sftp()
    sftp.put(str(tar), f"{REMOTE}/bottele.tar.gz")
    tar.unlink(missing_ok=True)
    for sh in ("deploy/vps-bootstrap.sh", "deploy/first-boot.sh", "deploy/install-on-vps.sh", "deploy/vps-reset-password.sh"):
        lf_upload(sftp, sh)
    sftp.close()

    cmd = (
        f"cd {REMOTE} && tar xzf bottele.tar.gz && rm -f bottele.tar.gz && "
        "docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --remove-orphans api admin bot caddy 2>&1 | tail -20"
    )
    _, o, e = c.exec_command(cmd, timeout=900)
    o.channel.settimeout(900)
    status = o.channel.recv_exit_status()
    sys.stdout.buffer.write(o.read())
    sys.stdout.buffer.write(e.read())
    c.close()
    sys.exit(status)


if __name__ == "__main__":
    main()
