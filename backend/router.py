"""Merkezi komut / niyet yönlendirici (HTTP ve WebSocket ortak katmanı)."""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import Any

from backend.models.state import AppState

logger = logging.getLogger(__name__)


class CommandRouter:
    """Windows kontrol ve entegrasyon komutlarını ilgili modüllere yönlendirir."""

    def __init__(self, state: AppState) -> None:
        self.state = state

    async def execute_launch(
        self, app_name: str, query: str | None = None, dry_run: bool = False, source: str = "api"
    ) -> dict[str, Any]:
        try:
            from windows_control.launcher import launch_app  # type: ignore

            result = await asyncio.to_thread(launch_app, app_name, query, dry_run)
        except ImportError as exc:
            result = {
                "ok": False,
                "error": f"windows_control.launcher modülü kullanılamıyor: {exc}",
            }
        except Exception as exc:
            logger.exception("launch_app hatası: %s", exc)
            result = {"ok": False, "error": str(exc)}

        if not isinstance(result, dict):
            result = {"ok": True, "result": result}

        self.state.log_command(
            source=source,
            command=f"launch:{app_name}" + (f"?q={query}" if query else ""),
            result=result,
        )
        await self.state.event_bus.publish("command.launch", result, source=source)
        return result

    async def execute_terminal(
        self, command: str, timeout: int = 30, dry_run: bool = False, source: str = "api"
    ) -> dict[str, Any]:
        try:
            from windows_control.terminal_agent import run_command  # type: ignore

            result = await asyncio.to_thread(run_command, command, timeout, dry_run)
        except ImportError as exc:
            result = {
                "ok": False,
                "error": f"windows_control.terminal_agent modülü kullanılamıyor: {exc}",
            }
        except Exception as exc:
            logger.exception("run_command hatası: %s", exc)
            result = {"ok": False, "error": str(exc)}

        if not isinstance(result, dict):
            result = {"ok": True, "result": result}

        self.state.log_command(source=source, command=f"terminal:{command}", result=result)
        await self.state.event_bus.publish("command.terminal", result, source=source)
        return result

    async def execute_light(
        self,
        action: str = "status",
        on: bool | None = None,
        level: int | None = None,
        r: int | None = None,
        g: int | None = None,
        b: int | None = None,
        source: str = "api",
    ) -> dict[str, Any]:
        client = self.state.tuya
        if client is None:
            result: dict[str, Any] = {
                "ok": False,
                "configured": False,
                "error": "Tuya ışık entegrasyonu yüklü değil.",
            }
        else:
            try:
                if action == "power":
                    result = await asyncio.to_thread(client.set_power, bool(on))
                elif action == "brightness":
                    lvl = 50 if level is None else int(level)
                    result = await asyncio.to_thread(client.set_brightness, lvl)
                elif action == "color":
                    result = await asyncio.to_thread(
                        client.set_color,
                        int(r or 0),
                        int(g or 0),
                        int(b or 0),
                    )
                else:
                    result = await asyncio.to_thread(client.status)
            except Exception as exc:
                logger.exception("Tuya komutu hatası: %s", exc)
                result = {"ok": False, "error": str(exc)}

        if not isinstance(result, dict):
            result = {"ok": True, "result": result}

        self.state.log_command(source=source, command=f"light:{action}", result=result)
        await self.state.event_bus.publish("command.light", result, source=source)
        return result

    async def execute_spotify(
        self,
        action: str = "status",
        query: str | None = None,
        volume: int | None = None,
        source: str = "api",
    ) -> dict[str, Any]:
        client = self.state.spotify
        if client is None:
            result: dict[str, Any] = {
                "ok": False,
                "configured": False,
                "error": "Spotify entegrasyonu yüklü değil.",
            }
        else:
            try:
                if action == "track" or (action == "play" and query):
                    result = await asyncio.to_thread(client.play_track, query or "")
                elif action == "status":
                    configured = bool(
                        client.is_configured()
                        if callable(getattr(client, "is_configured", None))
                        else getattr(client, "is_configured", False)
                    )
                    result = {
                        "ok": configured,
                        "configured": configured,
                        "message": "Spotify yapılandırıldı."
                        if configured
                        else "Spotify kimlik bilgileri (.env) tanımlı değil.",
                    }
                elif action == "volume":
                    result = await asyncio.to_thread(
                        client.control, "volume", 50 if volume is None else int(volume)
                    )
                else:
                    result = await asyncio.to_thread(client.control, action)
            except Exception as exc:
                logger.exception("Spotify komutu hatası: %s", exc)
                result = {"ok": False, "error": str(exc)}

        if not isinstance(result, dict):
            result = {"ok": True, "result": result}

        self.state.log_command(source=source, command=f"spotify:{action}", result=result)
        await self.state.event_bus.publish("command.spotify", result, source=source)
        return result

    async def execute_blog(
        self,
        action: str = "prepare",
        repo_path: str | None = None,
        title: str | None = None,
        body: str | None = None,
        category: str | None = None,
        publish: bool = False,
        source: str = "api",
    ) -> dict[str, Any]:
        client = self.state.blog
        if client is None:
            result: dict[str, Any] = {
                "ok": False,
                "error": "exile-blog MCP entegrasyonu yüklü değil.",
            }
        else:
            try:
                if action == "publish":
                    result = await asyncio.to_thread(
                        client.publish_post,
                        title or "Gece Lena Güncellemesi",
                        body or "",
                        category,
                        publish,
                    )
                else:
                    target_repo = repo_path or str(self.state.config.project_root)
                    result = await asyncio.to_thread(
                        client.prepare_post_from_repo,
                        target_repo,
                        title,
                        publish,
                    )
            except Exception as exc:
                logger.exception("Blog komutu hatası: %s", exc)
                result = {"ok": False, "error": str(exc)}

        if not isinstance(result, dict):
            result = {"ok": True, "result": result}

        self.state.log_command(source=source, command=f"blog:{action}", result=result)
        await self.state.event_bus.publish("command.blog", result, source=source)
        return result

    async def execute_adb(
        self,
        action: str = "list_devices",
        package: str | None = None,
        text: str | None = None,
        serial: str | None = None,
        source: str = "api",
    ) -> dict[str, Any]:
        bridge = self.state.adb
        if bridge is None:
            result: dict[str, Any] = {
                "ok": False,
                "error": "ADB telefon köprüsü yüklü değil.",
            }
        else:
            try:
                if serial:
                    try:
                        from integrations.adb_phone import AdbPhoneBridge  # type: ignore

                        bridge = AdbPhoneBridge(serial=serial)
                    except Exception:
                        pass

                if action in {"list", "list_devices"}:
                    devices = await asyncio.to_thread(bridge.list_devices)
                    result = {"ok": True, "devices": devices}
                elif action == "launch_app":
                    result = await asyncio.to_thread(bridge.launch_app, package or "")
                elif action == "send_text":
                    result = await asyncio.to_thread(bridge.send_text, text or "")
                elif action == "screencap":
                    raw = await asyncio.to_thread(bridge.screencap)
                    if raw:
                        result = {
                            "ok": True,
                            "mime_type": "image/png",
                            "size_bytes": len(raw),
                            "image_base64": base64.b64encode(raw).decode("ascii"),
                        }
                    else:
                        result = {"ok": False, "error": "ADB ekran görüntüsü alınamadı."}
                else:
                    result = {"ok": False, "error": f"Bilinmeyen ADB eylemi: {action}"}
            except Exception as exc:
                logger.exception("ADB komutu hatası: %s", exc)
                result = {"ok": False, "error": str(exc)}

        if not isinstance(result, dict):
            result = {"ok": True, "result": result}

        self.state.log_command(source=source, command=f"adb:{action}", result=result)
        await self.state.event_bus.publish("command.adb", result, source=source)
        return result

    async def dispatch(
        self, action: str, params: dict[str, Any] | None = None, source: str = "ws"
    ) -> dict[str, Any]:
        """WebSocket ve genel çağrılar için tek giriş noktası."""
        p = params or {}
        norm = action.strip().lower()

        if norm == "launch":
            return await self.execute_launch(
                app_name=str(p.get("app_name", "")),
                query=p.get("query"),
                dry_run=bool(p.get("dry_run", False)),
                source=source,
            )
        if norm == "terminal":
            return await self.execute_terminal(
                command=str(p.get("command", "")),
                timeout=int(p.get("timeout", 30)),
                dry_run=bool(p.get("dry_run", False)),
                source=source,
            )
        if norm == "light":
            return await self.execute_light(
                action=str(p.get("action", "status")),
                on=p.get("on"),
                level=p.get("level"),
                r=p.get("r"),
                g=p.get("g"),
                b=p.get("b"),
                source=source,
            )
        if norm == "spotify":
            return await self.execute_spotify(
                action=str(p.get("action", "status")),
                query=p.get("query"),
                volume=p.get("volume"),
                source=source,
            )
        if norm == "blog":
            return await self.execute_blog(
                action=str(p.get("action", "prepare")),
                repo_path=p.get("repo_path"),
                title=p.get("title"),
                body=p.get("body"),
                category=p.get("category"),
                publish=bool(p.get("publish", False)),
                source=source,
            )
        if norm == "adb":
            return await self.execute_adb(
                action=str(p.get("action", "list_devices")),
                package=p.get("package"),
                text=p.get("text"),
                serial=p.get("serial"),
                source=source,
            )
        if norm == "ping":
            return {"ok": True, "pong": True, "uptime_seconds": self.state.uptime_seconds()}
        if norm == "stats":
            from backend.api.stats import collect_stats

            return await collect_stats(self.state)

        return {"ok": False, "error": f"Desteklenmeyen komut eylemi: {action}"}
