#!/usr/bin/env python3
"""Deploy BotTele lên VPS qua SSH/SFTP. Không lưu mật khẩu vào file."""
from __future__ import annotations

import argparse
import os
import sys
import tarfile
import tempfile
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vps_config import server_env_text, site_domain, site_url, vps_host, vps_password

ROOT = Path(__file__).resolve().parents[1]
REMOTE_DIR = "/opt/bottele"
DEFAULT_HOST = vps_host()
EXCLUDE_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".cursor",
    "agent-transcripts",
    "assets",
    "dist",
    ".venv",
    "venv",
}
EXCLUDE_FILES = {".pyc", ".pyo"}


def should_skip(path: Path) -> bool:
    parts = set(path.parts)
    if parts & EXCLUDE_DIRS:
        return True
    if path.suffix in EXCLUDE_FILES:
        return True
    return False


def make_tarball() -> Path:
    tmp = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
    tmp.close()
    tar_path = Path(tmp.name)
    with tarfile.open(tar_path, "w:gz") as tar:
        for item in ROOT.rglob("*"):
            if item.is_file() and not should_skip(item.relative_to(ROOT)):
                arc = item.relative_to(ROOT).as_posix()
                tar.add(item, arcname=arc)
    return tar_path


def connect(host: str, password: str, users: list[str]) -> tuple[paramiko.SSHClient, str]:
    last_err: Exception | None = None
    for user in users:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(host, username=user, password=password, timeout=30, allow_agent=False, look_for_keys=False)
            return client, user
        except Exception as exc:
            last_err = exc
            client.close()
    raise SystemExit(f"SSH failed: {last_err}")


def run(client: paramiko.SSHClient, cmd: str) -> None:
    print(f"$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd, get_pty=True)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    if out.strip():
        sys.stdout.buffer.write(out.rstrip().encode("utf-8", "replace") + b"\n")
    if err.strip():
        sys.stderr.buffer.write(err.rstrip().encode("utf-8", "replace") + b"\n")
    if exit_code != 0:
        raise SystemExit(f"Command failed ({exit_code}): {cmd}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--first-boot", action="store_true", help="VPS moi: bootstrap + stack + admin")
    parser.add_argument("--password", default=vps_password())
    parser.add_argument("--users", default="root,ssh")
    args = parser.parse_args()
    if not args.password:
        args.password = getpass_getpass()

    users = [u.strip() for u in args.users.split(",") if u.strip()]
    client, user = connect(args.host, args.password, users)
    print(f"Connected as {user}@{args.host}")

    try:
        run(client, f"mkdir -p {REMOTE_DIR}")
        tar_path = make_tarball()
        print(f"Uploading {tar_path.stat().st_size // 1024} KB...")
        sftp = client.open_sftp()
        try:
            sftp.put(str(tar_path), f"{REMOTE_DIR}/bottele.tar.gz")
        finally:
            sftp.close()
        tar_path.unlink(missing_ok=True)

        run(client, f"cd {REMOTE_DIR} && tar xzf bottele.tar.gz && rm -f bottele.tar.gz")
        sftp = client.open_sftp()
        try:
            for sh in (ROOT / "deploy").glob("*.sh"):
                rel = sh.relative_to(ROOT).as_posix()
                data = sh.read_bytes().replace(b"\r\n", b"\n")
                with sftp.file(f"{REMOTE_DIR}/{rel}", "wb") as f:
                    f.write(data)
        finally:
            sftp.close()
        env_body = server_env_text()
        if env_body:
            sftp = client.open_sftp()
            try:
                with sftp.file(f"{REMOTE_DIR}/.env", "w") as f:
                    f.write(env_body)
            finally:
                sftp.close()
        run(client, f"chmod +x {REMOTE_DIR}/deploy/*.sh")
        install_cmd = (
            f"bash {REMOTE_DIR}/deploy/first-boot.sh"
            if args.first_boot
            else f"bash {REMOTE_DIR}/deploy/install-on-vps.sh"
        )
        if not args.first_boot:
            run(client, f"bash {REMOTE_DIR}/deploy/vps-bootstrap.sh")
        run(client, install_cmd)
        run(client, f"curl -fsS https://{site_domain()}/health || curl -fsS http://127.0.0.1/health || true")
    finally:
        client.close()

    print(f"\nDone: {site_url()}")


def getpass_getpass() -> str:
    import getpass

    return getpass.getpass("VPS SSH password: ")


if __name__ == "__main__":
    main()
