"""Windows uygulama ve web hedefi baslatici (Turkce/Ingilizce takma ad destekli)."""

from __future__ import annotations

import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import quote, quote_plus

SUPPORTED_APPS: tuple[str, ...] = (
    "antigravity",
    "chatgpt",
    "obs",
    "gemini",
    "steam",
    "spotify",
    "youtube",
)

_TR_MAP = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "İ": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "c",
        "Ğ": "g",
        "Ö": "o",
        "Ş": "s",
        "Ü": "u",
    }
)

_ALIASES: dict[str, str] = {
    "antigravity": "antigravity",
    "anti gravity": "antigravity",
    "anti-gravity": "antigravity",
    "agy": "antigravity",
    "chatgpt": "chatgpt",
    "chat gpt": "chatgpt",
    "chat-gpt": "chatgpt",
    "gpt": "chatgpt",
    "openai": "chatgpt",
    "obs": "obs",
    "obs studio": "obs",
    "obs64": "obs",
    "kayit": "obs",
    "yayin": "obs",
    "gemini": "gemini",
    "google gemini": "gemini",
    "bard": "gemini",
    "steam": "steam",
    "oyun": "steam",
    "oyunlar": "steam",
    "spotify": "spotify",
    "muzik": "spotify",
    "sarki": "spotify",
    "youtube": "youtube",
    "yt": "youtube",
    "video": "youtube",
}


def _normalize_name(name: str) -> str:
    cleaned = name.strip().translate(_TR_MAP).lower()
    return " ".join(cleaned.split())


def resolve_app_alias(app_name: str) -> str | None:
    """Kullanici girdisini kanonik uygulama anahtarina cozumler."""
    if not app_name or not app_name.strip():
        return None
    normalized = _normalize_name(app_name)
    if normalized in _ALIASES:
        return _ALIASES[normalized]
    compact = normalized.replace(" ", "").replace("-", "")
    for alias, canonical in _ALIASES.items():
        if alias.replace(" ", "").replace("-", "") == compact:
            return canonical
    return None


def _find_executable(commands: tuple[str, ...], candidate_paths: tuple[str, ...]) -> str | None:
    for cmd in commands:
        found = shutil.which(cmd)
        if found:
            return found
    for raw_path in candidate_paths:
        expanded = os.path.expandvars(raw_path)
        if expanded and Path(expanded).is_file():
            return expanded
    return None


def _resolve_target(canonical: str, query: str | None) -> dict[str, Any]:
    q = query.strip() if query and query.strip() else None

    if canonical == "youtube":
        if q:
            if q.startswith(("http://", "https://")):
                url = q
            else:
                url = f"https://www.youtube.com/results?search_query={quote_plus(q)}"
        else:
            url = "https://www.youtube.com"
        return {
            "mode": "url",
            "target": url,
            "command": url,
            "argv": None,
            "cwd": None,
            "display_name": "YouTube",
        }

    if canonical == "spotify":
        if q:
            if q.startswith("spotify:"):
                uri = q
            elif q.startswith(("http://", "https://")):
                uri = q
            else:
                uri = f"spotify:search:{quote(q)}"
            return {
                "mode": "uri",
                "target": uri,
                "command": uri,
                "argv": None,
                "cwd": None,
                "display_name": "Spotify",
            }
        exe = _find_executable(
            ("spotify", "Spotify.exe"),
            (
                r"%APPDATA%\Spotify\Spotify.exe",
                r"%LOCALAPPDATA%\Microsoft\WindowsApps\Spotify.exe",
            ),
        )
        if exe:
            return {
                "mode": "executable",
                "target": exe,
                "command": f'"{exe}"',
                "argv": [exe],
                "cwd": str(Path(exe).parent),
                "display_name": "Spotify",
            }
        return {
            "mode": "uri",
            "target": "spotify:",
            "command": "spotify:",
            "argv": None,
            "cwd": None,
            "display_name": "Spotify",
        }

    if canonical == "steam":
        exe = _find_executable(
            ("steam", "steam.exe"),
            (
                r"%PROGRAMFILES(X86)%\Steam\steam.exe",
                r"%PROGRAMFILES%\Steam\steam.exe",
            ),
        )
        if q and q.startswith("steam://"):
            return {
                "mode": "uri",
                "target": q,
                "command": q,
                "argv": None,
                "cwd": None,
                "display_name": "Steam",
            }
        if exe:
            return {
                "mode": "executable",
                "target": exe,
                "command": f'"{exe}"',
                "argv": [exe],
                "cwd": str(Path(exe).parent),
                "display_name": "Steam",
            }
        return {
            "mode": "uri",
            "target": "steam://open/main",
            "command": "steam://open/main",
            "argv": None,
            "cwd": None,
            "display_name": "Steam",
        }

    if canonical == "obs":
        exe = _find_executable(
            ("obs64", "obs64.exe", "obs"),
            (
                r"%PROGRAMFILES%\obs-studio\bin\64bit\obs64.exe",
                r"%PROGRAMFILES(X86)%\obs-studio\bin\64bit\obs64.exe",
            ),
        )
        target = exe or r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"
        return {
            "mode": "executable",
            "target": target,
            "command": f'"{target}"',
            "argv": [target],
            "cwd": str(Path(target).parent) if exe else None,
            "found": exe is not None,
            "display_name": "OBS Studio",
        }

    if canonical == "antigravity":
        exe = _find_executable(
            ("antigravity", "Antigravity.exe", "agy"),
            (
                r"%LOCALAPPDATA%\Programs\Antigravity\Antigravity.exe",
                r"%LOCALAPPDATA%\Programs\antigravity\Antigravity.exe",
                r"%PROGRAMFILES%\Antigravity\Antigravity.exe",
            ),
        )
        if exe:
            argv = [exe, q] if q else [exe]
            cmd = f'"{exe}" "{q}"' if q else f'"{exe}"'
            return {
                "mode": "executable",
                "target": exe,
                "command": cmd,
                "argv": argv,
                "cwd": str(Path(exe).parent),
                "found": True,
                "display_name": "Antigravity",
            }
        fallback_cmd = f"antigravity {q}" if q else "antigravity"
        return {
            "mode": "command",
            "target": "antigravity",
            "command": fallback_cmd,
            "argv": ["antigravity", q] if q else ["antigravity"],
            "cwd": None,
            "found": False,
            "display_name": "Antigravity",
        }

    if canonical == "chatgpt":
        if q:
            url = f"https://chatgpt.com/?q={quote_plus(q)}"
            return {
                "mode": "url",
                "target": url,
                "command": url,
                "argv": None,
                "cwd": None,
                "display_name": "ChatGPT",
            }
        exe = _find_executable(
            ("chatgpt", "ChatGPT.exe"),
            (
                r"%LOCALAPPDATA%\Programs\ChatGPT\ChatGPT.exe",
                r"%LOCALAPPDATA%\Microsoft\WindowsApps\ChatGPT.exe",
            ),
        )
        if exe:
            return {
                "mode": "executable",
                "target": exe,
                "command": f'"{exe}"',
                "argv": [exe],
                "cwd": str(Path(exe).parent),
                "display_name": "ChatGPT",
            }
        url = "https://chatgpt.com"
        return {
            "mode": "url",
            "target": url,
            "command": url,
            "argv": None,
            "cwd": None,
            "display_name": "ChatGPT",
        }

    if canonical == "gemini":
        url = "https://gemini.google.com/app"
        return {
            "mode": "url",
            "target": url,
            "command": url,
            "argv": None,
            "cwd": None,
            "display_name": "Gemini",
        }

    raise ValueError(f"Desteklenmeyen uygulama anahtari: {canonical}")


def launch_app(app_name: str, query: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Desteklenen Windows uygulamalarini veya web hedeflerini baslatir.

    dry_run=True iken gercek surec baslatmadan cozumlenen komut/URL bilgisini dondurur.
    """
    canonical = resolve_app_alias(app_name)
    if canonical is None:
        return {
            "ok": False,
            "app": None,
            "requested_app": app_name,
            "query": query,
            "dry_run": dry_run,
            "mode": None,
            "target": None,
            "command": None,
            "launched": False,
            "error": f"Bilinmeyen uygulama: {app_name}",
            "supported_apps": list(SUPPORTED_APPS),
        }

    resolved = _resolve_target(canonical, query)
    display_name = resolved["display_name"]
    mode = resolved["mode"]
    target = resolved["target"]
    command = resolved["command"]

    result: dict[str, Any] = {
        "ok": True,
        "app": canonical,
        "display_name": display_name,
        "requested_app": app_name,
        "query": query,
        "dry_run": dry_run,
        "mode": mode,
        "target": target,
        "command": command,
        "launched": False,
    }
    if "found" in resolved:
        result["executable_found"] = resolved["found"]

    if dry_run:
        result["message"] = f"[dry-run] {display_name} hedefi cozumlendi: {command}"
        return result

    try:
        if mode in ("url", "uri"):
            if os.name == "nt" and hasattr(os, "startfile"):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                webbrowser.open(target)
        elif mode == "executable":
            argv = resolved["argv"] or [target]
            cwd = resolved.get("cwd")
            if not Path(target).is_file():
                return {
                    **result,
                    "ok": False,
                    "error": f"{display_name} bulunamadi: {target}",
                }
            creationflags = 0
            if os.name == "nt":
                creationflags = (
                    getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                )
            subprocess.Popen(
                argv,
                cwd=cwd,
                close_fds=True,
                creationflags=creationflags,
            )
        else:
            argv = resolved["argv"] or [target]
            subprocess.Popen(argv, close_fds=True)

        result["launched"] = True
        result["message"] = f"{display_name} baslatildi."
        return result
    except Exception as exc:  # pragma: no cover - OS runtime error
        return {
            **result,
            "ok": False,
            "error": f"{display_name} baslatilamadi: {exc}",
        }
