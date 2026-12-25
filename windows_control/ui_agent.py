"""Hafif Windows pencere listeleme, aktif pencere okuma ve odaklama yardimcisi (ctypes/user32)."""

from __future__ import annotations

import os
from typing import Any

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.windll.user32
    _WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _SW_RESTORE = 9
else:
    ctypes = None  # type: ignore[assignment]
    wintypes = None  # type: ignore[assignment]
    _user32 = None
    _WNDENUMPROC = None
    _SW_RESTORE = 9


def _read_window_info(hwnd: int) -> dict[str, Any]:
    length = _user32.GetWindowTextLengthW(hwnd)
    title_buf = ctypes.create_unicode_buffer(length + 1)
    _user32.GetWindowTextW(hwnd, title_buf, length + 1)

    class_buf = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, class_buf, 256)

    pid = wintypes.DWORD(0)
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

    return {
        "hwnd": int(hwnd),
        "title": title_buf.value,
        "class_name": class_buf.value,
        "pid": int(pid.value),
        "is_visible": bool(_user32.IsWindowVisible(hwnd)),
    }


def get_active_window() -> dict[str, Any] | None:
    """Su anda odakta olan pencerenin baslik ve kimlik bilgilerini dondurur."""
    if os.name != "nt" or _user32 is None:
        return None
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return None
    return _read_window_info(int(hwnd))


def list_windows(include_untitled: bool = False, visible_only: bool = True) -> list[dict[str, Any]]:
    """Acik Windows pencerelerini listeler."""
    if os.name != "nt" or _user32 is None:
        return []

    windows: list[dict[str, Any]] = []

    def _callback(hwnd: int, _lparam: int) -> bool:
        if visible_only and not _user32.IsWindowVisible(hwnd):
            return True
        info = _read_window_info(int(hwnd))
        if not include_untitled and not info["title"].strip():
            return True
        windows.append(info)
        return True

    proc = _WNDENUMPROC(_callback)
    _user32.EnumWindows(proc, 0)
    return windows


def focus_window(title_substring: str | None = None, hwnd: int | None = None) -> dict[str, Any]:
    """Baslik parcasi veya HWND ile pencereyi one getirir ve odaklar."""
    if os.name != "nt" or _user32 is None:
        return {"ok": False, "error": "Yalnizca Windows uzerinde desteklenir."}

    target_info: dict[str, Any] | None = None
    if hwnd is not None:
        if not _user32.IsWindow(int(hwnd)):
            return {"ok": False, "error": f"Gecersiz pencere kimligi (HWND): {hwnd}"}
        target_info = _read_window_info(int(hwnd))
    elif title_substring:
        needle = title_substring.strip().lower()
        for win in list_windows(include_untitled=False, visible_only=True):
            if needle in win["title"].lower():
                target_info = win
                break
        if target_info is None:
            return {"ok": False, "error": f"Eslesen pencere bulunamadi: {title_substring}"}
    else:
        return {"ok": False, "error": "title_substring veya hwnd belirtilmelidir."}

    target_hwnd = target_info["hwnd"]
    try:
        if _user32.IsIconic(target_hwnd):
            _user32.ShowWindow(target_hwnd, _SW_RESTORE)
        focused = bool(_user32.SetForegroundWindow(target_hwnd))
        return {
            "ok": True,
            "focused": focused,
            "window": target_info,
        }
    except Exception as exc:
        return {"ok": False, "error": f"Pencere odaklanamadi: {exc}", "window": target_info}
