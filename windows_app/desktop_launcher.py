"""Gece Lena masaustu uygulama penceresi baslaticisi (Edge/Chrome --app modu)."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

DEFAULT_APP_URL = "http://127.0.0.1:8765"

_BROWSER_CANDIDATES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "edge",
        ("msedge", "msedge.exe"),
        (
            r"%PROGRAMFILES(X86)%\Microsoft\Edge\Application\msedge.exe",
            r"%PROGRAMFILES%\Microsoft\Edge\Application\msedge.exe",
            r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe",
        ),
    ),
    (
        "chrome",
        ("chrome", "chrome.exe"),
        (
            r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe",
            r"%PROGRAMFILES(X86)%\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        ),
    ),
)


def find_app_browser() -> tuple[str | None, str | None]:
    """Windows'ta --app modunu destekleyen Edge veya Chrome yolunu dondurur."""
    for browser_name, commands, paths in _BROWSER_CANDIDATES:
        for cmd in commands:
            found = shutil.which(cmd)
            if found:
                return browser_name, found
        for raw_path in paths:
            expanded = os.path.expandvars(raw_path)
            if expanded and Path(expanded).is_file():
                return browser_name, expanded
    return None, None


def get_default_profile_dir() -> Path:
    """Bagimsiz masaustu penceresi icin yerel kullanici profil klasorunu dondurur."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        profile = Path(local_app_data) / "GeceLena" / "desktop-profile"
    else:
        profile = Path(tempfile.gettempdir()) / "gece-lena-desktop-profile"
    return profile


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
    width: int = 1440,
    height: int = 900,
    profile_dir: str | Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Gece Lena panelini adres cubuksuz gercek masaustu penceresi olarak acar.

    Edge veya Chrome bulunamazsa varsayilan tarayicida (webbrowser.open) acar.
    """
    browser_name, browser_exe = find_app_browser()
    profile_path = Path(profile_dir) if profile_dir is not None else get_default_profile_dir()

    if browser_exe:
        argv = [
            browser_exe,
            f"--app={url}",
            f"--window-size={int(width)},{int(height)}",
            f"--user-data-dir={profile_path}",
            "--no-first-run",
            "--disable-default-apps",
        ]
        result: dict[str, Any] = {
            "ok": True,
            "mode": "app_window",
            "browser": browser_name,
            "executable": browser_exe,
            "url": url,
            "window_size": f"{int(width)},{int(height)}",
            "profile_dir": str(profile_path),
            "argv": argv,
            "launched": False,
            "dry_run": dry_run,
        }
        if dry_run:
            return result

        try:
            profile_path.mkdir(parents=True, exist_ok=True)
            creationflags = 0
            if os.name == "nt":
                creationflags = (
                    getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                )
            subprocess.Popen(argv, close_fds=True, creationflags=creationflags)
            result["launched"] = True
            return result
        except Exception as exc:
            return {
                **result,
                "ok": False,
                "error": f"Masaustu penceresi acilamadi: {exc}",
            }

    fallback_result: dict[str, Any] = {
        "ok": True,
        "mode": "webbrowser_fallback",
        "browser": "default",
        "executable": None,
        "url": url,
        "window_size": f"{int(width)},{int(height)}",
        "profile_dir": None,
        "argv": None,
        "launched": False,
        "dry_run": dry_run,
    }
    if dry_run:
        return fallback_result

    opened = webbrowser.open(url)
    fallback_result["launched"] = bool(opened)
    fallback_result["ok"] = bool(opened)
    return fallback_result
