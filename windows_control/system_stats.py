"""Sistem istatistikleri toplayicisi (psutil/fallback + nvidia-smi + uptime)."""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import socket
import subprocess
import time
from datetime import datetime, timezone
from typing import Any

try:
    import psutil  # type: ignore[import-not-found]
except ImportError:
    psutil = None


def _format_uptime(seconds: float) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}g")
    if hours or days:
        parts.append(f"{hours}s")
    parts.append(f"{minutes}dk")
    parts.append(f"{secs}sn")
    return " ".join(parts)


def _windows_uptime_seconds() -> float | None:
    if os.name != "nt":
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.GetTickCount64.restype = ctypes.c_uint64
        return float(kernel32.GetTickCount64()) / 1000.0
    except Exception:
        return None


def _windows_memory_fallback() -> dict[str, Any]:
    if os.name != "nt":
        return {"total_mb": None, "used_mb": None, "available_mb": None, "percent": None}

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    try:
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        total_mb = round(stat.ullTotalPhys / (1024 * 1024), 1)
        avail_mb = round(stat.ullAvailPhys / (1024 * 1024), 1)
        used_mb = round(total_mb - avail_mb, 1)
        return {
            "total_mb": total_mb,
            "used_mb": used_mb,
            "available_mb": avail_mb,
            "percent": float(stat.dwMemoryLoad),
        }
    except Exception:
        return {"total_mb": None, "used_mb": None, "available_mb": None, "percent": None}


def _collect_gpu_nvidia() -> dict[str, Any]:
    if not shutil.which("nvidia-smi"):
        return {"available": False, "reason": "nvidia-smi bulunamadi"}

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,temperature.gpu,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3,
            check=False,
            creationflags=creationflags,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return {"available": False, "reason": proc.stderr.strip() or "GPU verisi alinamadi"}

        first_line = proc.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        if len(parts) < 5:
            return {"available": False, "reason": f"Beklenmeyen nvidia-smi ciktisi: {first_line}"}

        def _to_float(val: str) -> float | None:
            try:
                return float(val)
            except ValueError:
                return None

        mem_used = _to_float(parts[2])
        mem_total = _to_float(parts[3])
        mem_pct = round((mem_used / mem_total) * 100.0, 1) if (mem_used is not None and mem_total) else None

        return {
            "available": True,
            "name": parts[0],
            "temperature_c": _to_float(parts[1]),
            "vram_used_mb": mem_used,
            "vram_total_mb": mem_total,
            "vram_percent": mem_pct,
            "utilization_percent": _to_float(parts[4]),
        }
    except subprocess.TimeoutExpired:
        return {"available": False, "reason": "nvidia-smi zaman asimina ugradi"}
    except Exception as exc:
        return {"available": False, "reason": str(exc)}


def get_system_stats() -> dict[str, Any]:
    """CPU, RAM, disk, NVIDIA GPU ve uptime bilgilerini sozluk olarak dondurur."""
    now = time.time()
    uptime_seconds: float | None = None
    cpu_info: dict[str, Any]
    memory_info: dict[str, Any]
    disk_info: dict[str, Any]

    if psutil is not None:
        try:
            boot_time = psutil.boot_time()
            uptime_seconds = max(0.0, now - boot_time)
        except Exception:
            uptime_seconds = _windows_uptime_seconds()

        try:
            cpu_info = {
                "percent": psutil.cpu_percent(interval=0.1),
                "cores_logical": psutil.cpu_count(logical=True),
                "cores_physical": psutil.cpu_count(logical=False),
            }
        except Exception:
            cpu_info = {
                "percent": None,
                "cores_logical": os.cpu_count(),
                "cores_physical": None,
            }

        try:
            vm = psutil.virtual_memory()
            memory_info = {
                "total_mb": round(vm.total / (1024 * 1024), 1),
                "used_mb": round(vm.used / (1024 * 1024), 1),
                "available_mb": round(vm.available / (1024 * 1024), 1),
                "percent": float(vm.percent),
            }
        except Exception:
            memory_info = _windows_memory_fallback()

        try:
            root_path = os.path.splitdrive(os.getcwd())[0] + "\\" if os.name == "nt" else "/"
            du = psutil.disk_usage(root_path)
            disk_info = {
                "path": root_path,
                "total_gb": round(du.total / (1024 ** 3), 2),
                "used_gb": round(du.used / (1024 ** 3), 2),
                "free_gb": round(du.free / (1024 ** 3), 2),
                "percent": float(du.percent),
            }
        except Exception:
            disk_info = {"path": None, "total_gb": None, "used_gb": None, "free_gb": None, "percent": None}
    else:
        uptime_seconds = _windows_uptime_seconds()
        cpu_info = {
            "percent": None,
            "cores_logical": os.cpu_count(),
            "cores_physical": None,
        }
        memory_info = _windows_memory_fallback()
        try:
            root_path = os.path.splitdrive(os.getcwd())[0] + "\\" if os.name == "nt" else "/"
            du = shutil.disk_usage(root_path)
            used = du.total - du.free
            disk_info = {
                "path": root_path,
                "total_gb": round(du.total / (1024 ** 3), 2),
                "used_gb": round(used / (1024 ** 3), 2),
                "free_gb": round(du.free / (1024 ** 3), 2),
                "percent": round((used / du.total) * 100.0, 1) if du.total else None,
            }
        except Exception:
            disk_info = {"path": None, "total_gb": None, "used_gb": None, "free_gb": None, "percent": None}

    gpu_info = _collect_gpu_nvidia()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "psutil_available": psutil is not None,
        "uptime_seconds": round(uptime_seconds, 1) if uptime_seconds is not None else None,
        "uptime_human": _format_uptime(uptime_seconds) if uptime_seconds is not None else None,
        "cpu": cpu_info,
        "memory": memory_info,
        "disk": disk_info,
        "gpu": gpu_info,
    }
