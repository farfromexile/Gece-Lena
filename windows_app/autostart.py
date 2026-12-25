"""Windows baslangicina (HKCU\\...\\Run) Gece Lena kaydi ekleme/kaldirma yardimcilari.

Onemli: Bu modul import edildiginde kayit defterine (registry) ASLA yazmaz.
Tum degisiklikler yalnizca ilgili fonksiyonlar acikca cagrildiginda yapilir.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
DEFAULT_APP_NAME = "GeceLena"


def _get_winreg():
    if os.name != "nt":
        return None
    import winreg

    return winreg


def build_default_launch_command() -> str:
    """Varsayilan tray uygulamasi baslatma komutunu olusturur."""
    project_root = Path(__file__).resolve().parent.parent
    tray_script = project_root / "windows_app" / "tray.py"

    exe_path = Path(sys.executable)
    pythonw = exe_path.with_name("pythonw.exe")
    runner = pythonw if pythonw.is_file() else exe_path
    return f'"{runner}" "{tray_script}"'


def get_autostart_command(app_name: str = DEFAULT_APP_NAME) -> str | None:
    """Registry'de tanimli baslangic komutunu dondurur (yoksa None)."""
    winreg = _get_winreg()
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _reg_type = winreg.QueryValueEx(key, app_name)
            return str(value)
    except FileNotFoundError:
        return None
    except OSError:
        return None


def is_autostart_enabled(app_name: str = DEFAULT_APP_NAME) -> bool:
    """Windows baslangic kaydinin etkin olup olmadigini kontrol eder."""
    return get_autostart_command(app_name=app_name) is not None


def enable_autostart(command: str | None = None, app_name: str = DEFAULT_APP_NAME) -> dict[str, Any]:
    """HKCU Run anahtarina Gece Lena baslangic kaydini ekler/gunceller."""
    winreg = _get_winreg()
    if winreg is None:
        return {"ok": False, "enabled": False, "error": "Yalnizca Windows uzerinde desteklenir."}

    launch_cmd = command.strip() if command and command.strip() else build_default_launch_command()
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, launch_cmd)
        return {
            "ok": True,
            "enabled": True,
            "app_name": app_name,
            "key_path": f"HKCU\\{RUN_KEY_PATH}",
            "command": launch_cmd,
        }
    except OSError as exc:
        return {
            "ok": False,
            "enabled": False,
            "app_name": app_name,
            "error": f"Baslangic kaydi eklenemedi: {exc}",
        }


def disable_autostart(app_name: str = DEFAULT_APP_NAME) -> dict[str, Any]:
    """HKCU Run anahtarindan Gece Lena baslangic kaydini kaldirir."""
    winreg = _get_winreg()
    if winreg is None:
        return {"ok": False, "enabled": False, "error": "Yalnizca Windows uzerinde desteklenir."}

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, app_name)
        return {
            "ok": True,
            "enabled": False,
            "removed": True,
            "app_name": app_name,
            "key_path": f"HKCU\\{RUN_KEY_PATH}",
        }
    except FileNotFoundError:
        return {
            "ok": True,
            "enabled": False,
            "removed": False,
            "app_name": app_name,
            "key_path": f"HKCU\\{RUN_KEY_PATH}",
        }
    except OSError as exc:
        return {
            "ok": False,
            "app_name": app_name,
            "error": f"Baslangic kaydi kaldirilamadi: {exc}",
        }


def get_autostart_status(app_name: str = DEFAULT_APP_NAME) -> dict[str, Any]:
    """Mevcut Windows baslangic kaydi durumunu sozluk olarak dondurur."""
    cmd = get_autostart_command(app_name=app_name)
    return {
        "supported": os.name == "nt",
        "app_name": app_name,
        "key_path": f"HKCU\\{RUN_KEY_PATH}",
        "enabled": cmd is not None,
        "command": cmd,
    }
