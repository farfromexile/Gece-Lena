"""Fiyakali Windows sistem tepsisi uygulamasi (pystray + arka plan uvicorn)."""

from __future__ import annotations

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

from windows_app.icon_gen import DEFAULT_ICON_PATH, generate_icon
from windows_control.screenshot import capture_screen
from windows_control.system_stats import get_system_stats

try:
    import pystray  # type: ignore[import-not-found]
except ImportError:
    pystray = None  # type: ignore[assignment]

try:
    import uvicorn  # type: ignore[import-not-found]
except ImportError:
    uvicorn = None  # type: ignore[assignment]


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
                name="fiyakali-uvicorn",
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


class FiyakaliTrayApp:
    """Sistem tepsisinde calisan ve FastAPI backend'i ayakta tutan ana uygulama."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8765,
        app_target: str = "backend.main:app",
        icon_path: Path = DEFAULT_ICON_PATH,
    ) -> None:
        self.server = BackendServerRunner(app_target=app_target, host=host, port=port)
        self.icon_path = icon_path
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

    def _on_status(self, _icon: Any = None, _item: Any = None) -> None:
        stats = get_system_stats()
        srv_state = f"Calisiyor ({self.server.host}:{self.server.port})" if self.server.is_running else "Durdu"
        if self.server.last_error:
            srv_state = f"Hata: {self.server.last_error}"

        mem = stats.get("memory", {})
        gpu = stats.get("gpu", {})
        gpu_text = (
            f"{gpu.get('name')} | {gpu.get('temperature_c')} C | {gpu.get('utilization_percent')}%"
            if gpu.get("available")
            else "Yok"
        )
        summary = (
            f"Sunucu: {srv_state}\n"
            f"RAM: %{mem.get('percent')}\n"
            f"GPU: {gpu_text}\n"
            f"Uptime: {stats.get('uptime_human')}"
        )
        self._notify("Fiyakalı Durum", summary)

    def _on_screenshot_test(self, _icon: Any = None, _item: Any = None) -> None:
        try:
            data, mime = capture_screen(format="jpeg", quality=80, max_width=1280)
            out_path = Path(tempfile.gettempdir()) / "fiyakali_screenshot_test.jpg"
            out_path.write_bytes(data)
            size_kb = round(len(data) / 1024, 1)
            self._notify(
                "Ekran Görüntüsü Testi",
                f"Basarili ({mime}, {size_kb} KB)\nKayit: {out_path}",
            )
        except Exception as exc:
            self._notify("Ekran Görüntüsü Testi", f"Hata: {exc}")

    def _on_restart_server(self, _icon: Any = None, _item: Any = None) -> None:
        def _do_restart() -> None:
            ok = self.server.restart()
            if ok:
                self._notify(
                    "Fiyakalı Sunucu",
                    f"Yeniden baslatildi: http://{self.server.host}:{self.server.port}",
                )
            else:
                self._notify("Fiyakalı Sunucu", f"Baslatilamadi: {self.server.last_error}")

        threading.Thread(target=_do_restart, name="fiyakali-restart", daemon=True).start()

    def _on_exit(self, _icon: Any = None, _item: Any = None) -> None:
        self.server.stop()
        if self._icon is not None:
            self._icon.stop()

    def _build_menu(self) -> Any:
        return pystray.Menu(
            pystray.MenuItem("Durum", self._on_status),
            pystray.MenuItem("Ekran Görüntüsü Testi", self._on_screenshot_test),
            pystray.MenuItem("Sunucuyu Yeniden Başlat", self._on_restart_server),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Çıkış", self._on_exit),
        )

    def run(self) -> None:
        if pystray is None:
            raise RuntimeError("Sistem tepsisi icin 'pystray' paketi yuklu olmalidir.")

        self.server.start()
        icon_image = _load_tray_icon_image(self.icon_path)
        self._icon = pystray.Icon(
            name="Fiyakali",
            icon=icon_image,
            title="Fiyakalı Asistan",
            menu=self._build_menu(),
        )
        try:
            self._icon.run()
        finally:
            self.server.stop()


def main() -> None:
    host = os.environ.get("FIYAKALI_HOST", "127.0.0.1")
    port_raw = os.environ.get("FIYAKALI_PORT", "8765")
    try:
        port = int(port_raw)
    except ValueError:
        port = 8765

    tray = FiyakaliTrayApp(host=host, port=port)
    tray.run()


if __name__ == "__main__":
    main()
