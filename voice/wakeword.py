"""openWakeWord ("Gece", "Lena", "Gece Lena") dinleyici iskeleti ve model yolu kontrolü."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable

try:
    import openwakeword  # type: ignore[import-not-found]
    from openwakeword.model import Model as OWWModel  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    openwakeword = None
    OWWModel = None

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "gece_lena.onnx"
DEFAULT_WAKE_WORDS = ("gece", "lena", "gece lena")


class WakeWordListener:
    """'Gece', 'Lena' ve 'Gece Lena' wake-word algılama servisi iskeleti."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        threshold: float = 0.5,
        phrase: str = "Gece Lena",
        wake_words: list[str] | tuple[str, ...] | None = None,
    ) -> None:
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        self.threshold = max(0.1, min(0.99, float(threshold)))
        self.phrase = phrase
        self.wake_words = [
            w.strip().lower() for w in (wake_words or DEFAULT_WAKE_WORDS) if str(w).strip()
        ]
        self._running = False
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._model: Any = None

    def model_exists(self) -> bool:
        """Eğitilmiş `.onnx` wake-word model dosyasının varlığını kontrol eder."""
        return self.model_path.exists() and self.model_path.is_file()

    def get_status(self) -> dict[str, Any]:
        """Paket kurulumu, model dosyası ve dinleyici durumunu raporlar."""
        return {
            "ok": True,
            "phrase": self.phrase,
            "wake_words": self.wake_words,
            "running": self._running,
            "threshold": self.threshold,
            "openwakeword_installed": openwakeword is not None,
            "model_path": str(self.model_path),
            "model_exists": self.model_exists(),
            "message": (
                "Wake-word dinleyici hazır."
                if (openwakeword is not None and self.model_exists())
                else "Wake-word için openWakeWord paketi ve 'gece_lena.onnx' modeli gerekiyor."
            ),
        }

    def start(self, callback: Callable[[str, float], Any] | None = None) -> dict[str, Any]:
        """Wake-word dinleme döngüsünü başlatır (eksik gereksinimleri güvenle bildirir)."""
        if self._running:
            return {
                "ok": True,
                "already_running": True,
                "message": "Wake-word dinleyici zaten çalışıyor.",
            }
        if OWWModel is None:
            return {
                "ok": False,
                "error": "openwakeword_not_installed",
                "message": "openWakeWord kurulu değil. Kurulum: pip install openwakeword",
            }
        if not self.model_exists():
            return {
                "ok": False,
                "error": "wakeword_model_missing",
                "model_path": str(self.model_path),
                "message": (
                    f"Wake-word modeli bulunamadı: {self.model_path}. "
                    "Özel 'gece_lena.onnx' modelini bu yola yerleştirin."
                ),
            }

        try:
            self._model = OWWModel(wakeword_models=[str(self.model_path)])
        except Exception as exc:
            return {
                "ok": False,
                "error": "wakeword_load_error",
                "detail": str(exc),
                "message": f"Wake-word modeli yüklenemedi: {exc}",
            }

        self._stop_event.clear()
        self._running = True

        def _loop() -> None:
            # Gerçek ses akışı için pyaudio / sounddevice entegrasyonu sonraki adımda bağlanır.
            while not self._stop_event.wait(0.25):
                _ = callback
            self._running = False

        self._thread = threading.Thread(target=_loop, daemon=True, name="gece-lena-wakeword")
        self._thread.start()
        return {
            "ok": True,
            "running": True,
            "model_path": str(self.model_path),
            "message": f"'{self.phrase}' wake-word dinleyicisi başlatıldı (mikrofon akışı iskelet modunda).",
        }

    def stop(self) -> dict[str, Any]:
        """Wake-word dinleme döngüsünü durdurur."""
        if not self._running:
            return {
                "ok": True,
                "stopped": False,
                "message": "Wake-word dinleyici zaten durdurulmuş.",
            }
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._running = False
        return {
            "ok": True,
            "stopped": True,
            "message": "Wake-word dinleyici durduruldu.",
        }
