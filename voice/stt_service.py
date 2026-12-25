"""RTX 3060 lokal STT (konuşmadan metne) sarmalayıcısı.

Öncelik sırası: `RealtimeSTT` -> `faster-whisper`. Ağır model dosyaları
modül import edilirken yüklenmez; yalnızca `load()` veya `transcribe_file()`
çağrıldığında devreye girer. Eksik paket durumunda temiz durum raporu verir.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

try:
    import RealtimeSTT  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    RealtimeSTT = None

try:
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    WhisperModel = None


class STTService:
    """Türkçe odaklı Faster-Whisper / RealtimeSTT sarmalayıcısı."""

    def __init__(
        self,
        model_size: str = "medium",
        language: str = "tr",
        device: str = "auto",
        compute_type: str = "auto",
    ) -> None:
        self.model_size = model_size
        self.language = language
        self.device = device
        self.compute_type = compute_type
        self._model: Any = None
        self._recorder: Any = None
        self._active_backend: str | None = None

    @staticmethod
    def _has_cuda_gpu() -> bool:
        if shutil.which("nvidia-smi") is None:
            return False
        try:
            proc = subprocess.run(
                ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return proc.returncode == 0 and bool(proc.stdout.strip())
        except Exception:
            return False

    def _resolve_device_and_compute(self) -> tuple[str, str]:
        dev = self.device
        ctype = self.compute_type
        if dev == "auto":
            dev = "cuda" if self._has_cuda_gpu() else "cpu"
        if ctype == "auto":
            ctype = "float16" if dev == "cuda" else "int8"
        return dev, ctype

    def get_status(self) -> dict[str, Any]:
        """Kurulu STT arka uçlarını ve donanım uygunluğunu raporlar."""
        dev, ctype = self._resolve_device_and_compute()
        return {
            "ok": True,
            "loaded": self._model is not None or self._recorder is not None,
            "active_backend": self._active_backend,
            "realtimestt_installed": RealtimeSTT is not None,
            "faster_whisper_installed": WhisperModel is not None,
            "cuda_gpu_detected": self._has_cuda_gpu(),
            "resolved_device": dev,
            "resolved_compute_type": ctype,
            "model_size": self.model_size,
            "language": self.language,
            "message": (
                "STT servisi kullanıma hazır."
                if (RealtimeSTT is not None or WhisperModel is not None)
                else "STT paketi kurulu değil (opsiyonel). Kurulum: pip install faster-whisper RealtimeSTT"
            ),
        }

    def load(self, prefer_realtime: bool = False) -> dict[str, Any]:
        """Seçili STT modelini belleğe yükler."""
        dev, ctype = self._resolve_device_and_compute()
        try:
            if prefer_realtime and RealtimeSTT is not None:
                self._recorder = RealtimeSTT.AudioToTextRecorder(
                    model=self.model_size,
                    language=self.language,
                    device=dev,
                    compute_type=ctype,
                )
                self._active_backend = "realtimestt"
                return {
                    "ok": True,
                    "backend": "realtimestt",
                    "device": dev,
                    "message": "RealtimeSTT kaydedici yüklendi.",
                }

            if WhisperModel is not None:
                self._model = WhisperModel(
                    self.model_size,
                    device=dev,
                    compute_type=ctype,
                )
                self._active_backend = "faster-whisper"
                return {
                    "ok": True,
                    "backend": "faster-whisper",
                    "device": dev,
                    "compute_type": ctype,
                    "message": f"Faster-Whisper ({self.model_size}) yüklendi.",
                }

            return {
                "ok": False,
                "error": "stt_dependency_missing",
                "message": "Ne 'faster-whisper' ne de 'RealtimeSTT' kurulu.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "stt_load_error",
                "detail": str(exc),
                "message": f"STT modeli yüklenemedi: {exc}",
            }

    def transcribe_file(self, audio_path: str) -> dict[str, Any]:
        """Bir ses dosyasını metne çevirir."""
        path = Path(audio_path)
        if not path.exists():
            return {
                "ok": False,
                "error": "audio_not_found",
                "message": f"Ses dosyası bulunamadı: {path}",
            }
        if self._model is None:
            load_res = self.load(prefer_realtime=False)
            if not load_res.get("ok"):
                return load_res
        try:
            segments, info = self._model.transcribe(str(path), language=self.language)
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            return {
                "ok": True,
                "backend": "faster-whisper",
                "language": getattr(info, "language", self.language),
                "text": text,
                "message": "Ses dosyası yazıya döküldü.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "stt_transcribe_error",
                "detail": str(exc),
                "message": f"Ses çözümleme hatası: {exc}",
            }

    def listen_once(self) -> dict[str, Any]:
        """RealtimeSTT ile mikrofondan tek cümlelik dikte alır."""
        if RealtimeSTT is None:
            return {
                "ok": False,
                "error": "realtimestt_missing",
                "message": "Canlı mikrofon diktesi için 'RealtimeSTT' kurulu değil.",
            }
        if self._recorder is None:
            load_res = self.load(prefer_realtime=True)
            if not load_res.get("ok"):
                return load_res
        try:
            text = self._recorder.text()
            return {
                "ok": True,
                "backend": "realtimestt",
                "text": (text or "").strip(),
                "message": "Dikte alındı.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "stt_listen_error",
                "detail": str(exc),
                "message": f"Mikrofon dikte hatası: {exc}",
            }
