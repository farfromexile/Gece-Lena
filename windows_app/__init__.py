"""Gece Lena Windows sistem tepsisi ve native Flutter baslatici paketi."""

from .autostart import (
    disable_autostart,
    enable_autostart,
    get_autostart_command,
    get_autostart_status,
    is_autostart_enabled,
)
from .desktop_launcher import (
    find_flutter_executable,
    get_flutter_exe_candidates,
    open_desktop_window,
    wait_for_server,
)
from .icon_gen import DEFAULT_ICON_PATH, generate_icon

__all__ = [
    "DEFAULT_ICON_PATH",
    "generate_icon",
    "get_flutter_exe_candidates",
    "find_flutter_executable",
    "open_desktop_window",
    "wait_for_server",
    "is_autostart_enabled",
    "get_autostart_command",
    "enable_autostart",
    "disable_autostart",
    "get_autostart_status",
]
