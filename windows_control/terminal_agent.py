"""Guvenli PowerShell komut calistiricisi (dry-run + yikici kalip korumasi)."""

from __future__ import annotations

import os
import re
import subprocess
from typing import Any

# Tehlikeli/yikici sistem komutlarini yakalayan basit guvenlik kalip listesi.
_BLOCKED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("format-volume", re.compile(r"\bformat-volume\b", re.IGNORECASE)),
    ("format-drive", re.compile(r"\bformat(\.com)?\s+[a-z]:", re.IGNORECASE)),
    ("diskpart", re.compile(r"\bdiskpart\b", re.IGNORECASE)),
    ("clear-disk", re.compile(r"\b(clear-disk|initialize-disk|remove-partition)\b", re.IGNORECASE)),
    ("rm-rf-root", re.compile(r"\brm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r)\s+(/|\*|[a-z]:\\)", re.IGNORECASE)),
    (
        "remove-item-system",
        re.compile(
            r"\b(remove-item|ri|del|erase|rd|rmdir)\b.*\b(c:\\windows|c:\\system32|c:\\\s*$|c:\\\"|c:\\')",
            re.IGNORECASE,
        ),
    ),
    (
        "rd-sq-drive",
        re.compile(r"\b(rd|rmdir|del)\s+/[sqf]+(\s+/[sqf]+)*\s+[\"']?[a-z]:\\(\s|$|[\"'])", re.IGNORECASE),
    ),
    ("reg-delete-hklm", re.compile(r"\breg\s+delete\s+(hklm|hkey_local_machine)\\", re.IGNORECASE)),
    ("bcdedit", re.compile(r"\b(bcdedit|bootrec|vssadmin\s+delete\s+shadows)\b", re.IGNORECASE)),
    ("power-off", re.compile(r"\b(shutdown(\.exe)?\s+[/\-][sr]|stop-computer|restart-computer)\b", re.IGNORECASE)),
    ("cipher-wipe", re.compile(r"\bcipher\s+/w:", re.IGNORECASE)),
    ("download-iex", re.compile(r"\b(iex|invoke-expression)\b.*\b(irm|iwr|invoke-webrequest|downloadstring)\b", re.IGNORECASE)),
    ("fork-bomb", re.compile(r":\(\)\s*\{\s*:\|:&\s*\};:")),
)


def check_command_safety(command: str) -> tuple[bool, str | None]:
    """Komut guvenli mi kontrol eder; (guvenli_mi, kural_adi) dondurur."""
    for rule_name, pattern in _BLOCKED_PATTERNS:
        if pattern.search(command):
            return False, rule_name
    return True, None


def run_command(command: str, timeout: int = 30, dry_run: bool = False) -> dict[str, Any]:
    """PowerShell komutunu guvenli bicimde calistirir veya dry-run onizlemesi dondurur."""
    cmd_text = (command or "").strip()
    if not cmd_text:
        return {
            "ok": False,
            "blocked": False,
            "executed": False,
            "dry_run": dry_run,
            "command": command,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "error": "Bos komut calistirilamaz.",
        }

    safe, rule = check_command_safety(cmd_text)
    if not safe:
        return {
            "ok": False,
            "blocked": True,
            "rule": rule,
            "executed": False,
            "dry_run": dry_run,
            "command": cmd_text,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "error": f"Guvenlik engeli: Tehlikeli komut kalibi algilandi ({rule}).",
        }

    shell_bin = "powershell.exe" if os.name == "nt" else "pwsh"
    argv = [
        shell_bin,
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        cmd_text,
    ]
    effective_timeout = max(1, min(int(timeout), 300))

    if dry_run:
        return {
            "ok": True,
            "blocked": False,
            "executed": False,
            "dry_run": True,
            "shell": shell_bin,
            "argv": argv,
            "command": cmd_text,
            "timeout": effective_timeout,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "message": "[dry-run] Komut dogrulandi, calistirilmadi.",
        }

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=effective_timeout,
            check=False,
            creationflags=creationflags,
        )
        return {
            "ok": proc.returncode == 0,
            "blocked": False,
            "executed": True,
            "dry_run": False,
            "shell": shell_bin,
            "command": cmd_text,
            "timeout": effective_timeout,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return {
            "ok": False,
            "blocked": False,
            "executed": True,
            "dry_run": False,
            "shell": shell_bin,
            "command": cmd_text,
            "timeout": effective_timeout,
            "returncode": None,
            "stdout": stdout,
            "stderr": stderr,
            "error": f"Komut zaman asimina ugradi ({effective_timeout}s).",
        }
    except FileNotFoundError as exc:
        return {
            "ok": False,
            "blocked": False,
            "executed": False,
            "dry_run": False,
            "shell": shell_bin,
            "command": cmd_text,
            "timeout": effective_timeout,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "error": f"Kabuk bulunamadi ({shell_bin}): {exc}",
        }
