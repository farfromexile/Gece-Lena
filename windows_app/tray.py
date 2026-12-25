"""Gece Lena Windows backend ve native Flutter masaustu baslaticisi."""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from PIL import Image

# Dogrudan script olarak calistirildiginda proje kokunu sys.path'e ekle
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from windows_app.desktop_launcher import open_desktop_window, wait_for_server
from windows_app.icon_gen import DEFAULT_ICON_PATH, generate_icon
from windows_control.screenshot import capture_screen

try:
    import pystray  # type: ignore[import-not-found]
except ImportError:
    pystray = None  # type: ignore[assignment]

try:
    import uvicorn  # type: ignore[import-not-found]
except ImportError:
    uvicorn = None  # type: ignore[assignment]


def _load_default_host_port() -> tuple[str, int]:
    host = os.environ.get("GECE_LENA_HOST", "127.0.0.1")
    port_env = os.environ.get("GECE_LENA_PORT")
    if port_env:
        try:
            return host, int(port_env)
        except ValueError:
            pass

    config_path = _PROJECT_ROOT / "config.yaml"
    if config_path.is_file():
        try:
            import yaml  # type: ignore[import-not-found]

            data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            server_cfg = data.get("server") or {}
            cfg_host = server_cfg.get("host")
            cfg_port = server_cfg.get("port")
            if isinstance(cfg_host, str) and cfg_host.strip():
                host = cfg_host.strip()
            if cfg_port is not None:
                return host, int(cfg_port)
        except Exception:
            pass

    return host, 8765


class BackendServerRunner:
    """FastAPI backend sunucusunu arka plan thread'inde yonetir."""

    def __init__(
        self,
        app_target: str = "backend.main:app",
        host: str = "127.0.0.1",
        port: int = 8765,
    ) -> None:
        self.app_target = app_target
        self.host = host
        self.port = port
        self._server: Any = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._last_error: str | None = None

    @property
    def base_url(self) -> str:
        connect_host = "127.0.0.1" if self.host in ("0.0.0.0", "::", "") else self.host
        return f"http://{connect_host}:{self.port}"

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and self._server is not None

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def start(self) -> bool:
        with self._lock:
            if self.is_running:
                return True
            if uvicorn is None:
                self._last_error = "uvicorn paketi yuklu degil."
                return False

            self._last_error = None
            config = uvicorn.Config(
                self.app_target,
                host=self.host,
                port=self.port,
                log_level="warning",
                access_log=False,
            )
            server = uvicorn.Server(config)
            self._server = server

            def _serve() -> None:
                try:
                    server.run()
                except Exception as exc:
                    self._last_error = str(exc)

            self._thread = threading.Thread(
                target=_serve,
                name="gece-lena-uvicorn",
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            server = self._server
            thread = self._thread
            self._server = None
            self._thread = None

        if server is not None:
            server.should_exit = True
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)

    def restart(self, timeout: float = 5.0) -> bool:
        self.stop(timeout=timeout)
        time.sleep(0.25)
        return self.start()


def _load_tray_icon_image(icon_path: Path = DEFAULT_ICON_PATH) -> Image.Image:
    if not icon_path.is_file():
        generate_icon(icon_path)
    return Image.open(icon_path).convert("RGBA")


class GeceLenaTrayApp:
    """Sistem tepsisinde calisan, FastAPI backend'i ve native Flutter uygulamasini yoneten uygulama."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8765,
        app_target: str = "backend.main:app",
        icon_path: Path = DEFAULT_ICON_PATH,
        open_window_on_start: bool = True,
    ) -> None:
        self.server = BackendServerRunner(app_target=app_target, host=host, port=port)
        self.icon_path = icon_path
        self.open_window_on_start = open_window_on_start
        self._icon: Any = None

    def _notify(self, title: str, message: str) -> None:
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
                return
            except Exception:
                pass
        if os.name == "nt":
            try:
                ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)
            except Exception:
                pass

    def _open_panel_when_ready(self, wait_timeout: float = 10.0) -> None:
        url = self.server.base_url
        ready = wait_for_server(url, timeout=wait_timeout)
        if not ready and self.server.last_error:
            self._notify("Gece Lena Paneli", f"Sunucu hazir degil: {self.server.last_error}")
            return
        res = open_desktop_window(url=url)
        if not res.get("ok"):
            self._notify("Gece Lena Paneli", str(res.get("error") or "Native uygulama acilamadi."))

    def _on_open_panel(self, _icon: Any = None, _item: Any = None) -> None:
        threading.Thread(
            target=self._open_panel_when_ready,
            args=(5.0,),
            name="gece-lena-open-window",
            daemon=True,
        ).start()

    def _on_screenshot(self, _icon: Any = None, _item: Any = None) -> None:
        try:
            data, mime = capture_screen(format="jpeg", quality=80, max_width=1920)
            out_path = Path(tempfile.gettempdir()) / "gece_lena_screenshot_test.jpg"
            out_path.write_bytes(data)
            size_kb = round(len(data) / 1024, 1)
            self._notify(
                "Anlık SS Alındı",
                f"Basarili ({mime}, {size_kb} KB)\nKayit: {out_path}",
            )
        except Exception as exc:
            self._notify("Anlık SS Al", f"Hata: {exc}")

    def _on_restart_server(self, _icon: Any = None, _item: Any = None) -> None:
        def _do_restart() -> None:
            ok = self.server.restart()
            if ok and wait_for_server(self.server.base_url, timeout=10.0):
                self._notify(
                    "Gece Lena Sunucu",
                    f"Yeniden baslatildi: {self.server.base_url}",
                )
            elif ok:
                self._notify(
                    "Gece Lena Sunucu",
                    f"Sunucu baslatildi ancak /healthz yanit vermedi: {self.server.base_url}",
                )
            else:
                self._notify("Gece Lena Sunucu", f"Baslatilamadi: {self.server.last_error}")

        threading.Thread(target=_do_restart, name="gece-lena-restart", daemon=True).start()

    def _on_exit(self, _icon: Any = None, _item: Any = None) -> None:
        self.server.stop()
        if self._icon is not None:
            self._icon.stop()

    def _build_menu(self) -> Any:
        return pystray.Menu(
            pystray.MenuItem("Gece Lena Panelini Aç", self._on_open_panel, default=True),
            pystray.MenuItem("Anlık SS Al", self._on_screenshot),
            pystray.MenuItem("Sunucuyu Yeniden Başlat", self._on_restart_server),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Çıkış", self._on_exit),
        )

    def run(self) -> None:
        if pystray is None:
            raise RuntimeError("Sistem tepsisi icin 'pystray' paketi yuklu olmalidir.")

        self.server.start()
        if self.open_window_on_start:
            threading.Thread(
                target=self._open_panel_when_ready,
                args=(10.0,),
                name="gece-lena-initial-window",
                daemon=True,
            ).start()

        icon_image = _load_tray_icon_image(self.icon_path)
        self._icon = pystray.Icon(
            name="GeceLena",
            icon=icon_image,
            title="Gece Lena Asistan",
            menu=self._build_menu(),
        )
        try:
            self._icon.run()
        finally:
            self.server.stop()


def run_backend_only(host: str, port: int, app_target: str = "backend.main:app") -> None:
    """Flutter kendi tepsi desteğini kullanırken yalnızca FastAPI sunucusunu çalıştırır."""
    if uvicorn is None:
        raise RuntimeError("Backend calistirmak icin 'uvicorn' paketi yuklu olmalidir.")
    uvicorn.run(app_target, host=host, port=port, log_level="info")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_host, default_port = _load_default_host_port()
    parser = argparse.ArgumentParser(
        description="Gece Lena Windows backend ve native Flutter başlatıcısı"
    )
    parser.add_argument("--host", default=default_host, help="Backend dinleme adresi")
    parser.add_argument("--port", type=int, default=default_port, help="Backend port numarasi")
    parser.add_argument(
        "--no-window",
        action="store_true",
        help="Acilista native Flutter penceresini acmadan yalnizca sistem tepsisinde baslat",
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="Tepsi ikonu veya Flutter penceresi acmadan yalnizca FastAPI backend sunucusunu baslat",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    if args.backend_only:
        run_backend_only(host=args.host, port=args.port)
        return

    tray = GeceLenaTrayApp(
        host=args.host,
        port=args.port,
        open_window_on_start=not args.no_window,
    )
    tray.run()


if __name__ == "__main__":
    main()
