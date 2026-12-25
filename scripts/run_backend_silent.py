"""Gece Lena penceresiz (pythonw.exe) FastAPI arka plan başlatıcısı.

`pythonw.exe` altında `sys.stdout` ve `sys.stderr` `None` olduğu için
uvicorn'un `isatty()` çağrısında çökmesini önlemek amacıyla çıktıları
`%LOCALAPPDATA%\\GeceLena\\backend.log` dosyasına yönlendirir.
"""

from __future__ import annotations

import datetime as _dt
import os
import socket
import sys
from pathlib import Path

HOST = "0.0.0.0"
CHECK_HOST = "127.0.0.1"
PORT = int(os.environ.get("GECE_LENA_PORT", "8787"))

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _get_log_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    log_dir = Path(local_app_data) / "GeceLena"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / "backend.log"


def _is_port_listening(host: str, port: int, timeout: float = 0.6) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        try:
            sock.connect((host, port))
            return True
        except OSError:
            return False


class _LogStream:
    """`isatty()` destekleyen, satır arabelleksiz UTF-8 log akışı."""

    def __init__(self, fp) -> None:
        self._fp = fp
        self.encoding = "utf-8"

    def write(self, data: str) -> int:
        if not data:
            return 0
        try:
            written = self._fp.write(data)
            self._fp.flush()
            return written
        except Exception:
            return 0

    def flush(self) -> None:
        try:
            self._fp.flush()
        except Exception:
            pass

    def isatty(self) -> bool:
        return False

    def fileno(self) -> int:
        return self._fp.fileno()


def main() -> int:
    log_path = _get_log_path()
    log_fp = open(log_path, "a", encoding="utf-8", buffering=1, errors="replace")
    stream = _LogStream(log_fp)
    sys.stdout = stream  # type: ignore[assignment]
    sys.stderr = stream  # type: ignore[assignment]

    stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if _is_port_listening(CHECK_HOST, PORT):
        print(f"[{stamp}] [Gece Lena] {CHECK_HOST}:{PORT} zaten dinleniyor; ikinci kopya açılmadı.")
        log_fp.close()
        return 0

    os.chdir(PROJECT_ROOT)
    root_str = str(PROJECT_ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)

    print(f"[{stamp}] [Gece Lena] Backend başlatılıyor ({HOST}:{PORT}) kök={root_str}")

    try:
        import uvicorn

        uvicorn.run(
            "backend.main:app",
            host=HOST,
            port=PORT,
            use_colors=False,
            log_level="info",
            access_log=True,
        )
    except Exception as exc:
        err_stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{err_stamp}] [Gece Lena] KRİTİK HATA: {exc!r}")
        log_fp.close()
        return 1

    log_fp.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
