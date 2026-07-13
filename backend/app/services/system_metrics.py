from __future__ import annotations

import asyncio
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

HOST_PROC = Path("/host/proc")
HOST_ROOT = Path("/host/root")
LOCAL_PROC = Path("/proc")


def _read_proc_path(name: str) -> Path:
    host = HOST_PROC / name
    if host.is_file():
        return host
    return LOCAL_PROC / name


def _parse_meminfo(path: Path) -> tuple[int, int, int]:
    data: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.strip().split()
        if not parts:
            continue
        try:
            data[key.strip()] = int(parts[0])
        except ValueError:
            continue
    kb_total = data.get("MemTotal", 0)
    kb_avail = data.get("MemAvailable", data.get("MemFree", 0))
    total = kb_total * 1024
    available = kb_avail * 1024
    used = max(0, total - available)
    return total, used, available


def _cpu_count() -> int:
    cpuinfo = _read_proc_path("cpuinfo")
    if not cpuinfo.is_file():
        return os.cpu_count() or 1
    return max(1, sum(1 for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines() if line.startswith("processor")))


def _read_load_avg() -> tuple[float, float, float]:
    path = _read_proc_path("loadavg")
    if not path.is_file():
        return 0.0, 0.0, 0.0
    parts = path.read_text(encoding="utf-8", errors="replace").split()
    return float(parts[0]), float(parts[1]), float(parts[2])


def _cpu_percent(sample_seconds: float = 0.15) -> float:
    stat = _read_proc_path("stat")
    if not stat.is_file():
        return 0.0

    def snap() -> tuple[int, int]:
        line = stat.read_text(encoding="utf-8", errors="replace").splitlines()[0]
        parts = line.split()
        nums = [int(x) for x in parts[1:]]
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
        total = sum(nums)
        return idle, total

    idle1, total1 = snap()
    time.sleep(sample_seconds)
    idle2, total2 = snap()
    dt = total2 - total1
    if dt <= 0:
        return 0.0
    return round(max(0.0, min(100.0, (1.0 - (idle2 - idle1) / dt) * 100)), 1)


def _disk_usage() -> tuple[int, int, int]:
    root = HOST_ROOT if HOST_ROOT.is_dir() else Path("/")
    usage = shutil.disk_usage(root)
    return usage.total, usage.used, usage.free


def _host_available() -> bool:
    return HOST_PROC.is_dir() and HOST_ROOT.is_dir()


def _docker_cpu_percent(stat: dict) -> float:
    try:
        cpu = stat["cpu_stats"]["cpu_usage"]["total_usage"]
        precpu = stat["precpu_stats"]["cpu_usage"]["total_usage"]
        system = stat["cpu_stats"]["system_cpu_usage"]
        presystem = stat["precpu_stats"]["system_cpu_usage"]
        cpu_delta = cpu - precpu
        system_delta = system - presystem
        if system_delta <= 0 or cpu_delta <= 0:
            return 0.0
        cpus = stat["cpu_stats"].get("online_cpus") or 1
        return round((cpu_delta / system_delta) * float(cpus) * 100.0, 1)
    except (KeyError, TypeError, ZeroDivisionError):
        return 0.0


def _container_row(item: dict, stat: dict) -> dict[str, str | float]:
    names = item.get("Names") or []
    raw_name = names[0].lstrip("/") if names else item.get("Id", "")[:12]
    mem = stat.get("memory_stats") or {}
    usage = int(mem.get("usage") or 0)
    limit = int(mem.get("limit") or usage or 1)
    mem_pct = round(usage / limit * 100, 1) if limit else 0.0
    return {
        "name": raw_name.removeprefix("bottele-").removesuffix("-1"),
        "cpu_percent": _docker_cpu_percent(stat),
        "memory_usage": f"{usage // 1_048_576}MiB / {limit // 1_048_576}MiB",
        "memory_percent": mem_pct,
    }


async def _fetch_container_stat(client: httpx.AsyncClient, item: dict) -> dict[str, str | float] | None:
    names = item.get("Names") or []
    raw_name = names[0].lstrip("/") if names else item.get("Id", "")[:12]
    if "bottele" not in raw_name:
        return None
    stat_resp = await client.get(f"/containers/{item['Id']}/stats", params={"stream": "false"})
    if stat_resp.status_code != 200:
        return None
    return _container_row(item, stat_resp.json())


async def _docker_container_stats() -> list[dict[str, str | float]]:
    sock = Path("/var/run/docker.sock")
    if not sock.exists():
        return []
    try:
        transport = httpx.AsyncHTTPTransport(uds=str(sock))
        async with httpx.AsyncClient(transport=transport, base_url="http://docker", timeout=10.0) as client:
            resp = await client.get("/containers/json")
            if resp.status_code != 200:
                return []
            results = await asyncio.gather(
                *[_fetch_container_stat(client, item) for item in resp.json()],
                return_exceptions=True,
            )
    except Exception:
        return []
    rows: list[dict[str, str | float]] = []
    for result in results:
        if isinstance(result, dict):
            rows.append(result)
    return rows


async def collect_system_metrics() -> dict:
    mem_path = _read_proc_path("meminfo")
    mem_total, mem_used, _ = _parse_meminfo(mem_path) if mem_path.is_file() else (0, 0, 0)
    disk_total, disk_used, _ = _disk_usage()
    cpu_count = _cpu_count()
    load1, load5, load15 = _read_load_avg()
    mem_pct = round(mem_used / mem_total * 100, 1) if mem_total else 0.0
    disk_pct = round(disk_used / disk_total * 100, 1) if disk_total else 0.0
    cpu_percent, containers = await asyncio.gather(
        asyncio.to_thread(_cpu_percent),
        _docker_container_stats(),
    )

    return {
        "available": mem_total > 0,
        "host_metrics": _host_available(),
        "hostname": os.uname().nodename,
        "cpu_count": cpu_count,
        "cpu_percent": cpu_percent,
        "load_avg": [load1, load5, load15],
        "memory_total_bytes": mem_total,
        "memory_used_bytes": mem_used,
        "memory_percent": mem_pct,
        "disk_total_bytes": disk_total,
        "disk_used_bytes": disk_used,
        "disk_percent": disk_pct,
        "containers": containers,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
