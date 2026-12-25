"""1. Telefon sürekli ADB köprüsü.

Bağlı Android cihazları listeler, uygulama başlatır, metin gönderir ve anlık
ekran görüntüsü (`screencap`) alır. `adb` bulunamazsa veya cihaz bağlı değilse
çökmeden güvenli yanıt döndürür.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


class AdbPhoneBridge:
    """Windows üzerinden Android ADB komut köprüsü."""

    def __init__(self, serial: str | None = None) -> None:
        self.serial = serial.strip() if isinstance(serial, str) and serial.strip() else None
        self.adb_path = self._find_adb()

    @staticmethod
    def _find_adb() -> str | None:
        found = shutil.which("adb")
        if found:
            return found
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            Path(local_app_data) / "Android" / "Sdk" / "platform-tools" / "adb.exe",
            Path("C:/Android/platform-tools/adb.exe"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return None

    def is_available(self) -> bool:
        """Sistemde kullanılabilir `adb` ikilisinin olup olmadığını döner."""
        return self.adb_path is not None

    def _base_cmd(self, serial: str | None = None) -> list[str]:
        cmd = [self.adb_path or "adb"]
        target = serial if serial is not None else self.serial
        if target:
            cmd.extend(["-s", target])
        return cmd

    def list_devices(self) -> list[dict[str, Any]]:
        """Bağlı ADB cihazlarını `[{serial, state, details}]` listesi olarak döndürür."""
        if not self.adb_path:
            return []
        try:
            proc = subprocess.run(
                [self.adb_path, "devices", "-l"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            if proc.returncode != 0:
                return []
            devices: list[dict[str, Any]] = []
            for line in proc.stdout.splitlines()[1:]:
                stripped = line.strip()
                if not stripped:
                    continue
                parts = stripped.split()
                if len(parts) < 2:
                    continue
                serial, state = parts[0], parts[1]
                details: dict[str, str] = {}
                for token in parts[2:]:
                    if ":" in token:
                        k, v = token.split(":", 1)
                        details[k] = v
                devices.append({"serial": serial, "state": state, "details": details})
            return devices
        except Exception:
            return []

    def launch_app(self, package: str) -> dict[str, Any]:
        """Verilen Android paket adını `monkey` ile başlatır."""
        pkg = (package or "").strip()
        if not pkg:
            return {
                "ok": False,
                "error": "empty_package",
                "message": "Başlatılacak Android paket adı boş olamaz.",
            }
        if not self.adb_path:
            return {
                "ok": False,
                "error": "adb_not_found",
                "message": "Sistemde 'adb' bulunamadı. Android Platform Tools kurulu olmalı.",
            }

        cmd = [
            *self._base_cmd(),
            "shell",
            "monkey",
            "-p",
            pkg,
            "-c",
            "android.intent.category.LAUNCHER",
            "1",
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            ok = proc.returncode == 0
            return {
                "ok": ok,
                "serial": self.serial,
                "package": pkg,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
                "message": (
                    f"Uygulama başlatıldı: {pkg}"
                    if ok
                    else f"Uygulama başlatılamadı ({pkg}): {proc.stderr.strip() or proc.stdout.strip()}"
                ),
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "adb_error",
                "detail": str(exc),
                "message": f"ADB uygulama başlatma hatası: {exc}",
            }

    def send_text(self, text: str) -> dict[str, Any]:
        """Aktif Android giriş alanına metin yazar (`input text`)."""
        if text is None or text == "":
            return {
                "ok": False,
                "error": "empty_text",
                "message": "Gönderilecek metin boş olamaz.",
            }
        if not self.adb_path:
            return {
                "ok": False,
                "error": "adb_not_found",
                "message": "Sistemde 'adb' bulunamadı.",
            }

        # ADB `input text` boşlukları `%s` olarak bekler ve kabuk özel karakterlerinden kaçılır.
        escaped = (
            text.replace("\\", "\\\\")
            .replace(" ", "%s")
            .replace('"', '\\"')
            .replace("'", "\\'")
            .replace("&", "\\&")
            .replace(";", "\\;")
        )
        cmd = [*self._base_cmd(), "shell", "input", "text", escaped]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            ok = proc.returncode == 0
            return {
                "ok": ok,
                "serial": self.serial,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
                "message": (
                    "Metin telefona gönderildi."
                    if ok
                    else f"Metin gönderilemedi: {proc.stderr.strip() or proc.stdout.strip()}"
                ),
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "adb_error",
                "detail": str(exc),
                "message": f"ADB metin gönderme hatası: {exc}",
            }

    def screencap(self) -> bytes | None:
        """Cihaz ekran görüntüsünü ham PNG baytları olarak döndürür; başarısızsa None."""
        if not self.adb_path:
            return None
        cmd = [*self._base_cmd(), "exec-out", "screencap", "-p"]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=15)
            if proc.returncode != 0 or not proc.stdout:
                return None
            # PNG imzası kontrolü
            if not proc.stdout.startswith(b"\x89PNG"):
                return None
            return proc.stdout
        except Exception:
            return None
