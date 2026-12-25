"""`scrcpy --new-display` sanal Android ekran yöneticisi."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


class ScrcpyRunner:
    """1. telefon için arka planda scrcpy sanal ekran süreci yönetimi."""

    def __init__(self, serial: str | None = None) -> None:
        self.serial = serial.strip() if isinstance(serial, str) and serial.strip() else None
        self.scrcpy_path = self._find_scrcpy()
        self._process: subprocess.Popen[bytes] | None = None

    @staticmethod
    def _find_scrcpy() -> str | None:
        found = shutil.which("scrcpy")
        if found:
            return found
        # WinGet yaygın kurulum yolu taraması
        winget_root = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
        if winget_root.exists():
            for exe in winget_root.glob("Genymobile.scrcpy*/*/scrcpy.exe"):
                if exe.exists():
                    return str(exe)
        return None

    def start_virtual_display(
        self,
        width: int = 720,
        height: int = 1280,
        dpi: int = 240,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """`scrcpy --new-display=<w>x<h>/<dpi>` ile sanal ekran başlatır."""
        w = max(240, int(width))
        h = max(240, int(height))
        d = max(120, int(dpi))

        exe = self.scrcpy_path or "scrcpy"
        cmd = [exe, f"--new-display={w}x{h}/{d}"]
        if self.serial:
            cmd.extend(["-s", self.serial])

        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "scrcpy_found": self.scrcpy_path is not None,
                "command": cmd,
                "message": f"Önizleme hazır: {' '.join(cmd)}",
            }

        if not self.scrcpy_path:
            return {
                "ok": False,
                "error": "scrcpy_not_found",
                "command": cmd,
                "message": "Sistemde 'scrcpy' bulunamadı. WinGet ile kurabilirsiniz: winget install Genymobile.scrcpy",
            }

        if self._process is not None and self._process.poll() is None:
            return {
                "ok": True,
                "already_running": True,
                "pid": self._process.pid,
                "command": cmd,
                "message": f"scrcpy zaten çalışıyor (PID: {self._process.pid}).",
            }

        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {
                "ok": True,
                "pid": self._process.pid,
                "command": cmd,
                "message": f"scrcpy sanal ekran başlatıldı ({w}x{h}@{d} DPI, PID: {self._process.pid}).",
            }
        except Exception as exc:
            self._process = None
            return {
                "ok": False,
                "error": "scrcpy_start_error",
                "detail": str(exc),
                "message": f"scrcpy başlatılamadı: {exc}",
            }

    def stop(self) -> dict[str, Any]:
        """Çalışan scrcpy sanal ekran sürecini durdurur."""
        if self._process is None:
            return {
                "ok": True,
                "stopped": False,
                "message": "Durdurulacak aktif scrcpy süreci yok.",
            }
        if self._process.poll() is not None:
            code = self._process.returncode
            self._process = None
            return {
                "ok": True,
                "stopped": False,
                "exit_code": code,
                "message": "scrcpy süreci zaten sonlanmış.",
            }
        try:
            pid = self._process.pid
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None
            return {
                "ok": True,
                "stopped": True,
                "pid": pid,
                "message": f"scrcpy süreci durduruldu (PID: {pid}).",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "scrcpy_stop_error",
                "detail": str(exc),
                "message": f"scrcpy durdurulamadı: {exc}",
            }
