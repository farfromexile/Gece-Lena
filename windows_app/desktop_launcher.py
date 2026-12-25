"""Gece Lena native Flutter Windows masaustu uygulamasi (.exe) baslaticisi."""

from __future__ import annotations

import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_APP_URL = "http://127.0.0.1:8765"
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def get_flutter_exe_candidates(project_root: Path | None = None) -> tuple[Path, ...]:
    """Derlenmis native Flutter Windows calistirilabilir aday yollarini dondurur."""
    root = Path(project_root) if project_root is not None else _PROJECT_ROOT
    return (
        root / "flutter_app" / "build" / "windows" / "x64" / "runner" / "Release" / "gece_lena.exe",
        root / "flutter_app" / "build" / "windows" / "x64" / "runner" / "Debug" / "gece_lena.exe",
    )


def find_flutter_executable(project_root: Path | None = None) -> Path | None:
    """Mevcut native Flutter gece_lena.exe dosyasini bulur (yoksa None)."""
    for candidate in get_flutter_exe_candidates(project_root):
        if candidate.is_file():
            return candidate
    return None


def wait_for_server(
    url: str = DEFAULT_APP_URL,
    timeout: float = 10.0,
    poll_interval: float = 0.2,
) -> bool:
    """Backend /healthz ucunun hazir olmasini bekler."""
    health_url = f"{url.rstrip('/')}/healthz"
    deadline = time.monotonic() + max(0.1, float(timeout))

    while time.monotonic() < deadline:
        try:
            req = urllib.request.Request(health_url, method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if 200 <= getattr(resp, "status", 0) < 300:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(max(0.05, float(poll_interval)))
    return False


def open_desktop_window(
    url: str = DEFAULT_APP_URL,
    executable: str | Path | None = None,
    project_root: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Gece Lena native Flutter masaustu uygulamasini (.exe) baslatir.

    Tarayici bagimliligi yoktur; yalnizca derlenmis native gece_lena.exe acilir.
    """
    exe_path = Path(executable) if executable is not None else find_flutter_executable(project_root)
    if exe_path is None or (not dry_run and not exe_path.is_file()):
        expected = get_flutter_exe_candidates(project_root)[0]
        return {
            "ok": False,
            "mode": "native_flutter",
            "executable": str(exe_path) if exe_path is not None else str(expected),
            "url": url,
            "argv": None,
            "launched": False,
            "dry_run": dry_run,
            "error": (
                f"Native Flutter uygulamasi bulunamadi: {expected}. "
                "Once 'flutter build windows --release' calistirin."
            ),
        }

    argv = [str(exe_path)]
    result: dict[str, Any] = {
        "ok": True,
        "mode": "native_flutter",
        "executable": str(exe_path),
        "url": url,
        "argv": argv,
        "launched": False,
        "dry_run": dry_run,
    }
    if dry_run:
        return result

    try:
        env = os.environ.copy()
        env.setdefault("GECE_LENA_API_URL", url)
        creationflags = 0
        if os.name == "nt":
            creationflags = (
                getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            )
        subprocess.Popen(
            argv,
            cwd=str(exe_path.parent),
            env=env,
            close_fds=True,
            creationflags=creationflags,
        )
        result["launched"] = True
        return result
    except Exception as exc:
        return {
            **result,
            "ok": False,
            "error": f"Native Flutter uygulamasi baslatilamadi: {exc}",
        }
