"""Gece Lena Windows sistem tepsisi ve masaustu uygulamasi paketi."""

from .autostart import (
    disable_autostart,
    enable_autostart,
    get_autostart_command,
    get_autostart_status,
    is_autostart_enabled,
)
from .desktop_launcher import find_app_browser, open_desktop_window, wait_for_server
from .icon_gen import DEFAULT_ICON_PATH, generate_icon

__all__ = [
    "DEFAULT_ICON_PATH",
    "generate_icon",
    "find_app_browser",
    "open_desktop_window",
    "wait_for_server",
    "is_autostart_enabled",
    "get_autostart_command",
    "enable_autostart",
    "disable_autostart",
    "get_autostart_status",
]
