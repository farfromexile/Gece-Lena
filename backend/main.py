"""Gece Lena merkezi FastAPI + WebSocket ana sunucusu."""

from __future__ import annotations

import asyncio
import html
import json
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from backend.api import commands, expenses, health, memory, research, screen, stats, voice
from backend.auth import verify_bearer_token, verify_websocket_token
from backend.config_loader import AppConfig, get_config
from backend.models.state import AppState
from backend.orchestrator import Orchestrator
from backend.router import CommandRouter

logger = logging.getLogger("gece_lena.backend")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)


def create_app(config: AppConfig | None = None, state: AppState | None = None) -> FastAPI:
    """Yapılandırılmış FastAPI uygulama örneği üretir."""
    cfg = config or get_config()
    app_state = state or AppState(config=cfg)
    orchestrator = Orchestrator(
        event_bus=app_state.event_bus,
        max_concurrent=cfg.max_concurrent_tasks,
    )
    router = CommandRouter(app_state)
    app_state.orchestrator = orchestrator
    app_state.router = router

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await orchestrator.start()

        # Obsidian otomatik senkron / izleme (yapılandırıldıysa arka planda başlat)
        if app_state.obsidian_sync is not None and cfg.obsidian_vault_path is not None:
            if cfg.obsidian_vault_path.exists():
                if cfg.obsidian_auto_sync:
                    async def _bg_obsidian_sync() -> None:
                        try:
                            res = await asyncio.to_thread(app_state.obsidian_sync.sync_once)
                            await app_state.event_bus.publish(
                                "memory.obsidian_synced",
                                res if isinstance(res, dict) else {"ok": True},
                                source="system",
                            )
                        except Exception as exc:
                            logger.warning("Başlangıç Obsidian senkronu atlandı: %s", exc)

                    orchestrator.submit(
                        kind="obsidian_sync",
                        title=f"Obsidian İlk Senkron ({cfg.obsidian_vault_path.name})",
                        coro_factory=_bg_obsidian_sync,
                    )
                if cfg.obsidian_watch_enabled:
                    try:
                        app_state.obsidian_sync.start_watching()
                    except Exception as exc:
                        logger.warning("Obsidian izleyici başlatılamadı: %s", exc)

        await app_state.event_bus.publish(
            "system.started",
            {"app": cfg.app_name, "version": cfg.version, "env": cfg.env},
            source="system",
        )
        logger.info("%s v%s hazır (%s:%s)", cfg.app_name, cfg.version, cfg.host, cfg.port)
        try:
            yield
        finally:
            if app_state.obsidian_sync is not None:
                try:
                    app_state.obsidian_sync.stop_watching()
                except Exception as exc:
                    logger.debug("Obsidian izleyici durdurma hatası: %s", exc)
            await orchestrator.stop()
            await app_state.event_bus.publish("system.stopped", {}, source="system")
            if app_state.db is not None and callable(getattr(app_state.db, "close", None)):
                try:
                    app_state.db.close()
                except Exception as exc:
                    logger.debug("Veritabanı kapatma hatası: %s", exc)

    app = FastAPI(
        title=f"{cfg.app_name} Core API",
        version=cfg.version,
        description="Windows 7/24 çekirdeği, çift telefon ve Galaxy Watch8 Classic için merkezi API.",
        lifespan=lifespan,
    )
    app.state.gece_lena = app_state

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Kök bilgi ucu (Native Flutter istemcileri için temiz JSON API durumu)
    @app.get("/", tags=["system"])
    async def api_root() -> dict:
        return {
            "status": "ok",
            "app": cfg.app_name,
            "version": cfg.version,
            "ui": "native-flutter",
            "theme": cfg.theme,
            "uptime_seconds": app_state.uptime_seconds(),
        }

    # Yerel masaüstü UI oturum bootstrap ucu (sadece loopback IP'lerine izin verilir)
    _loopback_hosts = {"127.0.0.1", "::1", "localhost", "testclient"}

    @app.get("/api/config/ui-bootstrap", tags=["system"])
    async def ui_bootstrap(request: Request) -> dict:
        client_host = (request.client.host if request.client else "").strip().lower()
        forwarded = request.headers.get("x-forwarded-for", "").strip()
        if forwarded:
            first_ip = forwarded.split(",", 1)[0].strip().lower()
            if first_ip not in _loopback_hosts:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="ui-bootstrap yalnızca yerel (loopback) istemcilere açıktır.",
                )
        if client_host not in _loopback_hosts:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ui-bootstrap yalnızca yerel (loopback) istemcilere açıktır.",
            )
        return {
            "token": cfg.api_token,
            "app_name": cfg.app_name,
            "theme": cfg.theme,
            "wake_words": cfg.wake_words,
            "persona": cfg.persona,
        }

    # Spotify OAuth geri dönüş ucu (tarayıcı yönlendirmesi için public)
    @app.get("/api/spotify/callback", tags=["integrations"])
    async def spotify_callback(
        request: Request,
        code: str | None = Query(default=None),
        error: str | None = Query(default=None),
        state: str | None = Query(default=None),
    ):
        accept = request.headers.get("accept", "").lower()
        payload = {
            "ok": bool(code and not error),
            "code": code,
            "error": error,
            "state": state,
            "message": (
                "Spotify yetkilendirme kodu alındı. Bu kodu OAuth kurulumunda kullanabilirsiniz."
                if code and not error
                else f"Spotify yetkilendirmesi tamamlanamadı: {error or 'code parametresi eksik'}"
            ),
        }
        if "application/json" in accept and "text/html" not in accept:
            return JSONResponse(payload, status_code=200 if payload["ok"] else 400)

        safe_code = html.escape(code or "")
        safe_error = html.escape(error or "")
        if code and not error:
            body_html = f"""
                <h1 style="color:#C8EB78;margin:0 0 12px;font-size:20px;">Spotify Bağlantısı Hazır</h1>
                <p style="color:#9A929E;margin:0 0 16px;">Yetkilendirme kodu başarıyla alındı. Aşağıdaki kodu kopyalayıp Gece Lena Spotify kurulumunda kullanabilirsin.</p>
                <pre id="sp-code" style="background:#1E1B21;border:1px solid #312B36;border-radius:10px;padding:12px;color:#FAF8F5;white-space:pre-wrap;word-break:break-all;font-size:13px;">{safe_code}</pre>
                <button onclick="navigator.clipboard.writeText(document.getElementById('sp-code').textContent)" style="margin-top:14px;background:#F25C7A;color:#09080A;border:0;border-radius:8px;padding:10px 16px;font-weight:700;cursor:pointer;">Kodu Kopyala</button>
            """
        else:
            body_html = f"""
                <h1 style="color:#F25C7A;margin:0 0 12px;font-size:20px;">Spotify Yetkilendirme Hatası</h1>
                <p style="color:#9A929E;margin:0;">{safe_error or "Yetkilendirme kodu (code) alınamadı. Lütfen tekrar deneyin."}</p>
            """
        page = f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>Gece Lena — Spotify OAuth</title></head>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#09080A;color:#FAF8F5;font-family:Segoe UI,system-ui,sans-serif;padding:24px;">
  <div style="max-width:560px;width:100%;background:#131115;border:1px solid #312B36;border-radius:16px;padding:28px;">
    <div style="font-size:12px;letter-spacing:0.12em;color:#4EC5D4;margin-bottom:8px;">GECE LENA · EXILE CYBER LABS</div>
    {body_html}
  </div>
</body></html>"""
        return HTMLResponse(page, status_code=200 if payload["ok"] else 400)

    # Public sağlık ucu (token gerektirmez)
    @app.get("/healthz", tags=["system"])
    async def healthz() -> dict:
        return {
            "status": "ok",
            "app": cfg.app_name,
            "version": cfg.version,
            "env": cfg.env,
            "uptime_seconds": app_state.uptime_seconds(),
            "ws_clients": app_state.event_bus.subscriber_count,
            "using_default_token": cfg.using_default_token,
        }

    # Bearer token korumalı /api/* yönlendiricileri
    auth_deps = [Depends(verify_bearer_token)]
    app.include_router(stats.router, prefix="/api", dependencies=auth_deps)
    app.include_router(commands.router, prefix="/api/commands", dependencies=auth_deps)
    app.include_router(screen.router, prefix="/api/screen", dependencies=auth_deps)
    app.include_router(research.router, prefix="/api/research", dependencies=auth_deps)
    app.include_router(health.router, prefix="/api/health", dependencies=auth_deps)
    app.include_router(expenses.router, prefix="/api/expenses", dependencies=auth_deps)
    app.include_router(memory.router, prefix="/api/memory", dependencies=auth_deps)
    app.include_router(voice.router, prefix="/api/voice", dependencies=auth_deps)

    # Canlı olay yayını + komut WebSocket ucu
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        if not verify_websocket_token(websocket):
            await websocket.close(code=1008, reason="Yetkisiz erişim: geçersiz token.")
            return

        await websocket.accept()
        queue = await app_state.event_bus.subscribe()

        await websocket.send_json(
            {
                "type": "ws.connected",
                "app": cfg.app_name,
                "version": cfg.version,
                "uptime_seconds": app_state.uptime_seconds(),
            }
        )

        async def _sender() -> None:
            while True:
                event = await queue.get()
                await websocket.send_json(event)

        async def _receiver() -> None:
            while True:
                raw_text = await websocket.receive_text()
                try:
                    message = json.loads(raw_text)
                except json.JSONDecodeError:
                    await websocket.send_json(
                        {"type": "error", "error": "Geçersiz JSON mesajı."}
                    )
                    continue

                if not isinstance(message, dict):
                    await websocket.send_json(
                        {"type": "error", "error": "Mesaj bir JSON nesnesi olmalıdır."}
                    )
                    continue

                msg_type = str(message.get("type", "command")).lower()
                request_id = message.get("request_id")
                if msg_type == "ping":
                    await websocket.send_json(
                        {"type": "pong", "request_id": request_id}
                    )
                    continue

                action = str(message.get("action") or "")
                params = message.get("params") or {}
                if not action:
                    await websocket.send_json(
                        {
                            "type": "command.result",
                            "request_id": request_id,
                            "ok": False,
                            "error": "'action' alanı zorunludur.",
                        }
                    )
                    continue

                result = await router.dispatch(action, params, source="ws")
                await websocket.send_json(
                    {
                        "type": "command.result",
                        "request_id": request_id,
                        "action": action,
                        "result": result,
                    }
                )

        sender_task = asyncio.create_task(_sender())
        receiver_task = asyncio.create_task(_receiver())
        try:
            done, pending = await asyncio.wait(
                {sender_task, receiver_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                exc = task.exception()
                if exc is not None and not isinstance(exc, WebSocketDisconnect):
                    logger.debug("WebSocket görev sonlandı: %s", exc)
        except WebSocketDisconnect:
            pass
        finally:
            await app_state.event_bus.unsubscribe(queue)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_config()
    uvicorn.run("backend.main:app", host=cfg.host, port=cfg.port, reload=False)
