"""Gece Lena merkezi FastAPI + WebSocket ana sunucusu."""

from __future__ import annotations

import asyncio
import base64
import html
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator
from urllib.parse import urlencode

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from backend.api import chat, commands, expenses, health, memory, research, screen, stats, voice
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

    # Yerel loopback kontrolü (ui-bootstrap ve spotify/login için)
    _loopback_hosts = {"127.0.0.1", "::1", "localhost", "testclient"}

    def _is_loopback_request(request: Request) -> bool:
        client_host = (request.client.host if request.client else "").strip().lower()
        forwarded = request.headers.get("x-forwarded-for", "").strip()
        if forwarded:
            first_ip = forwarded.split(",", 1)[0].strip().lower()
            if first_ip not in _loopback_hosts:
                return False
        return client_host in _loopback_hosts

    def _upsert_env_value(env_path: Path, key: str, value: str) -> None:
        pattern = re.compile(rf"^\s*#?\s*{re.escape(key)}\s*=.*$")
        new_line = f"{key}={value}"
        lines: list[str] = []
        if env_path.is_file():
            lines = env_path.read_text(encoding="utf-8").splitlines()
        replaced = False
        updated: list[str] = []
        for line in lines:
            if not replaced and pattern.match(line):
                updated.append(new_line)
                replaced = True
            else:
                updated.append(line)
        if not replaced:
            updated.append(new_line)
        env_path.write_text("\n".join(updated) + "\n", encoding="utf-8")

    def _render_spotify_html(body_html: str) -> str:
        return f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>Gece Lena — Spotify OAuth</title></head>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#09080A;color:#FAF8F5;font-family:Segoe UI,system-ui,sans-serif;padding:24px;">
  <div style="max-width:560px;width:100%;background:#131115;border:1px solid #312B36;border-radius:16px;padding:28px;">
    <div style="font-size:12px;letter-spacing:0.12em;color:#4EC5D4;margin-bottom:8px;">GECE LENA · EXILE CYBER LABS</div>
    {body_html}
  </div>
</body></html>"""

    @app.get("/api/config/ui-bootstrap", tags=["system"])
    async def ui_bootstrap(request: Request) -> dict:
        if not _is_loopback_request(request):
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

    # Spotify OAuth tek-tık giriş (yalnızca yerel loopback)
    @app.get("/api/spotify/login", tags=["integrations"])
    async def spotify_login(request: Request):
        if not _is_loopback_request(request):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="spotify/login yalnızca yerel (loopback) istemcilere açıktır.",
            )
        client_id = (cfg.spotify_client_id or os.getenv("SPOTIFY_CLIENT_ID", "")).strip()
        if not client_id:
            body_html = (
                '<h1 style="color:#F25C7A;margin:0 0 12px;font-size:20px;">'
                "SPOTIFY_CLIENT_ID Eksik</h1>"
                '<p style="color:#9A929E;margin:0;">Önce yerel .env dosyasına '
                "SPOTIFY_CLIENT_ID ve SPOTIFY_CLIENT_SECRET ekleyin.</p>"
            )
            return HTMLResponse(_render_spotify_html(body_html), status_code=400)

        query = urlencode(
            {
                "client_id": client_id,
                "response_type": "code",
                "redirect_uri": cfg.spotify_redirect_uri,
                "scope": "user-modify-playback-state user-read-playback-state user-read-currently-playing",
                "show_dialog": "true",
            }
        )
        return RedirectResponse(
            url=f"https://accounts.spotify.com/authorize?{query}",
            status_code=status.HTTP_302_FOUND,
        )

    # Spotify OAuth geri dönüş ucu (tarayıcı yönlendirmesi için public; otomatik refresh_token değişimi)
    @app.get("/api/spotify/callback", tags=["integrations"])
    async def spotify_callback(
        request: Request,
        code: str | None = Query(default=None),
        error: str | None = Query(default=None),
        state: str | None = Query(default=None),
    ):
        accept = request.headers.get("accept", "").lower()
        wants_json = "application/json" in accept and "text/html" not in accept

        if error or not code:
            safe_error = html.escape(error or "")
            payload = {
                "ok": False,
                "error": error or "missing_code",
                "state": state,
                "message": f"Spotify yetkilendirmesi tamamlanamadı: {error or 'code parametresi eksik'}",
            }
            if wants_json:
                return JSONResponse(payload, status_code=400)
            body_html = (
                '<h1 style="color:#F25C7A;margin:0 0 12px;font-size:20px;">'
                "Spotify Yetkilendirme Hatası</h1>"
                f'<p style="color:#9A929E;margin:0;">{safe_error or "Yetkilendirme kodu (code) alınamadı. Lütfen tekrar deneyin."}</p>'
            )
            return HTMLResponse(_render_spotify_html(body_html), status_code=400)

        client_id = (cfg.spotify_client_id or os.getenv("SPOTIFY_CLIENT_ID", "")).strip()
        client_secret = (cfg.spotify_client_secret or os.getenv("SPOTIFY_CLIENT_SECRET", "")).strip()

        if client_id and client_secret:
            basic_raw = f"{client_id}:{client_secret}".encode("utf-8")
            basic_hdr = base64.b64encode(basic_raw).decode("ascii")
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        "https://accounts.spotify.com/api/token",
                        data={
                            "grant_type": "authorization_code",
                            "code": code,
                            "redirect_uri": cfg.spotify_redirect_uri,
                        },
                        headers={
                            "Authorization": f"Basic {basic_hdr}",
                            "Content-Type": "application/x-www-form-urlencoded",
                        },
                    )
                token_data = resp.json() if resp.content else {}
            except Exception as exc:
                safe_exc = html.escape(str(exc))
                if wants_json:
                    return JSONResponse(
                        {"ok": False, "error": "token_exchange_failed", "message": str(exc)},
                        status_code=502,
                    )
                body_html = (
                    '<h1 style="color:#F25C7A;margin:0 0 12px;font-size:20px;">Token Alınamadı</h1>'
                    f'<p style="color:#9A929E;margin:0;">Spotify token isteği başarısız: {safe_exc}</p>'
                )
                return HTMLResponse(_render_spotify_html(body_html), status_code=502)

            refresh_token = str(token_data.get("refresh_token") or "").strip()
            if resp.status_code == 200 and refresh_token:
                env_path = cfg.project_root / ".env"
                _upsert_env_value(env_path, "SPOTIFY_REFRESH_TOKEN", refresh_token)
                os.environ["SPOTIFY_REFRESH_TOKEN"] = refresh_token
                cfg.spotify_refresh_token = refresh_token

                sp_client = getattr(app_state, "spotify", None)
                if sp_client is not None:
                    sp_client.client_id = client_id
                    sp_client.client_secret = client_secret
                    sp_client.redirect_uri = cfg.spotify_redirect_uri
                    sp_client.refresh_token = refresh_token
                    sp_client._sp = None
                    sp_client._access_token = None
                    app_state.module_status["integrations.spotify"] = "configured"

                await app_state.event_bus.publish(
                    "integrations.spotify_connected",
                    {"configured": True},
                    source="oauth",
                )
                if wants_json:
                    return JSONResponse(
                        {"ok": True, "configured": True, "message": "Spotify Premium bağlandı."}
                    )
                body_html = (
                    '<h1 style="color:#C8EB78;margin:0 0 12px;font-size:22px;">'
                    "Spotify Premium Bağlandı!</h1>"
                    '<p style="color:#FAF8F5;margin:0 0 8px;">Gece Lena artık Spotify hesabını anında kontrol edebilir.</p>'
                    '<p style="color:#9A929E;margin:0;font-size:13px;">Bu sekmeyi güvenle kapatabilirsin.</p>'
                )
                return HTMLResponse(_render_spotify_html(body_html), status_code=200)

            err_desc = str(
                token_data.get("error_description")
                or token_data.get("error")
                or f"HTTP {resp.status_code}"
            )
            if wants_json:
                return JSONResponse(
                    {"ok": False, "error": "token_exchange_error", "message": err_desc},
                    status_code=400,
                )
            body_html = (
                '<h1 style="color:#F25C7A;margin:0 0 12px;font-size:20px;">Spotify Token Hatası</h1>'
                f'<p style="color:#9A929E;margin:0;">{html.escape(err_desc)}</p>'
            )
            return HTMLResponse(_render_spotify_html(body_html), status_code=400)

        payload = {
            "ok": True,
            "code": code,
            "state": state,
            "message": "Spotify yetkilendirme kodu alındı. Otomatik değişim için .env içine SPOTIFY_CLIENT_ID ve SPOTIFY_CLIENT_SECRET ekleyin.",
        }
        if wants_json:
            return JSONResponse(payload, status_code=200)
        safe_code = html.escape(code)
        body_html = (
            '<h1 style="color:#C8EB78;margin:0 0 12px;font-size:20px;">Spotify Bağlantısı Hazır</h1>'
            '<p style="color:#9A929E;margin:0 0 16px;">Yetkilendirme kodu alındı. Otomatik yenileme için .env dosyasına client bilgilerini ekleyip /api/spotify/login ile tekrar bağlanabilirsin.</p>'
            f'<pre id="sp-code" style="background:#1E1B21;border:1px solid #312B36;border-radius:10px;padding:12px;color:#FAF8F5;white-space:pre-wrap;word-break:break-all;font-size:13px;">{safe_code}</pre>'
        )
        return HTMLResponse(_render_spotify_html(body_html), status_code=200)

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
    app.include_router(chat.router, prefix="/api/chat", dependencies=auth_deps)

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
