"""RTX 3060 lokal STT (konuşmadan metne) sarmalayıcısı.

Öncelik sırası: `faster-whisper` (varsayılan `small` model; CUDA `float16`,
hata durumunda otomatik CPU `int8` yedek) ve opsiyonel `RealtimeSTT`.
Ağır model dosyaları modül import edilirken yüklenmez; yalnızca `load()`,
`transcribe_file()`, `transcribe_bytes()` veya `record_and_transcribe()`
çağrıldığında devreye girer.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import tempfile
import time
import wave
from pathlib import Path
from typing import Any

try:
    import numpy as np  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    np = None  # type: ignore[assignment]

try:
    import sounddevice as sd  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    sd = None  # type: ignore[assignment]

try:
    import RealtimeSTT  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    RealtimeSTT = None

try:
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    WhisperModel = None


class STTService:
    """Türkçe odaklı Faster-Whisper / sounddevice sarmalayıcısı."""

    def __init__(
        self,
        model_size: str = "small",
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
        self._active_device: str | None = None
        self._active_compute_type: str | None = None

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

    @staticmethod
    def _detect_microphone() -> tuple[bool, str | None]:
        if sd is None:
            return False, None
        try:
            default_in = sd.default.device[0] if sd.default.device else None
            if default_in is not None and default_in >= 0:
                info = sd.query_devices(default_in, "input")
                if info and int(info.get("max_input_channels", 0)) > 0:
                    return True, str(info.get("name"))
            devices = sd.query_devices()
            for dev in devices:
                if int(dev.get("max_input_channels", 0)) > 0:
                    return True, str(dev.get("name"))
            return False, None
        except Exception:
            return False, None

    def _resolve_device_and_compute(self) -> tuple[str, str]:
        dev = self.device
        ctype = self.compute_type
        if dev == "auto":
            dev = "cuda" if self._has_cuda_gpu() else "cpu"
        if ctype == "auto":
            ctype = "float16" if dev == "cuda" else "int8"
        return dev, ctype

    def get_status(self) -> dict[str, Any]:
        """Kurulu STT arka uçlarını, RTX 3060 / CPU ve mikrofon durumunu raporlar."""
        dev, ctype = self._resolve_device_and_compute()
        mic_available, mic_name = self._detect_microphone()
        stt_ready = WhisperModel is not None or RealtimeSTT is not None
        active_device = self._active_device or dev
        active_compute = self._active_compute_type or ctype

        return {
            "ok": True,
            "stt_ready": stt_ready,
            "loaded": self._model is not None or self._recorder is not None,
            "device": active_device,
            "model": self.model_size,
            "mic_available": mic_available,
            "mic_name": mic_name,
            "active_backend": self._active_backend,
            "realtimestt_installed": RealtimeSTT is not None,
            "faster_whisper_installed": WhisperModel is not None,
            "sounddevice_installed": sd is not None,
            "cuda_gpu_detected": self._has_cuda_gpu(),
            "resolved_device": active_device,
            "resolved_compute_type": active_compute,
            "model_size": self.model_size,
            "language": self.language,
            "message": (
                f"STT servisi kullanıma hazır ({self.model_size} / {active_device})."
                if stt_ready
                else "STT paketi kurulu değil (opsiyonel). Kurulum: pip install faster-whisper sounddevice"
            ),
        }

    def load(self, prefer_realtime: bool = False) -> dict[str, Any]:
        """Seçili STT modelini belleğe yükler; CUDA hata verirse CPU int8 yedeğine düşer."""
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
                self._active_device = dev
                self._active_compute_type = ctype
                return {
                    "ok": True,
                    "backend": "realtimestt",
                    "device": dev,
                    "model": self.model_size,
                    "message": "RealtimeSTT kaydedici yüklendi.",
                }

            if WhisperModel is None:
                return {
                    "ok": False,
                    "error": "stt_dependency_missing",
                    "message": "Ne 'faster-whisper' ne de 'RealtimeSTT' kurulu.",
                }

            try:
                self._model = WhisperModel(
                    self.model_size,
                    device=dev,
                    compute_type=ctype,
                )
                self._active_backend = "faster-whisper"
                self._active_device = dev
                self._active_compute_type = ctype
                return {
                    "ok": True,
                    "backend": "faster-whisper",
                    "device": dev,
                    "compute_type": ctype,
                    "model": self.model_size,
                    "message": f"Faster-Whisper ({self.model_size}) {dev}/{ctype} ile yüklendi.",
                }
            except Exception as cuda_exc:
                if dev == "cuda":
                    # CUDA sürücü/cuDNN eksikse CPU int8 ile güvenli devam et
                    self._model = WhisperModel(
                        self.model_size,
                        device="cpu",
                        compute_type="int8",
                    )
                    self._active_backend = "faster-whisper"
                    self._active_device = "cpu"
                    self._active_compute_type = "int8"
                    return {
                        "ok": True,
                        "backend": "faster-whisper",
                        "device": "cpu",
                        "compute_type": "int8",
                        "model": self.model_size,
                        "fallback_reason": str(cuda_exc),
                        "message": (
                            f"CUDA yüklenemedi, Faster-Whisper ({self.model_size}) "
                            "CPU/int8 yedeğiyle yüklendi."
                        ),
                    }
                raise
        except Exception as exc:
            return {
                "ok": False,
                "error": "stt_load_error",
                "detail": str(exc),
                "message": f"STT modeli yüklenemedi: {exc}",
            }

    def transcribe_file(self, audio_path: str, language: str | None = None) -> dict[str, Any]:
        """Bir ses dosyasını Türkçe (veya seçili dilde) metne çevirir."""
        path = Path(audio_path)
        if not path.exists():
            return {
                "ok": False,
                "text": "",
                "error": "audio_not_found",
                "message": f"Ses dosyası bulunamadı: {path}",
            }
        lang = (language or self.language or "tr").strip()
        if self._model is None:
            load_res = self.load(prefer_realtime=False)
            if not load_res.get("ok"):
                return {**load_res, "text": "", "language": lang}

        started = time.perf_counter()
        try:
            segments, info = self._model.transcribe(str(path), language=lang, vad_filter=True)
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            duration_ms = int((time.perf_counter() - started) * 1000)
            return {
                "ok": True,
                "backend": "faster-whisper",
                "device": self._active_device,
                "model": self.model_size,
                "language": getattr(info, "language", lang),
                "text": text,
                "duration_ms": duration_ms,
                "error": None,
                "message": "Ses dosyası yazıya döküldü.",
            }
        except Exception as exc:
            if self._active_device == "cuda":
                # Runtime CUDA/cuBLAS hatasında bir kez CPU int8 ile yeniden dene
                try:
                    self._model = WhisperModel(
                        self.model_size,
                        device="cpu",
                        compute_type="int8",
                    )
                    self._active_device = "cpu"
                    self._active_compute_type = "int8"
                    segments, info = self._model.transcribe(
                        str(path), language=lang, vad_filter=True
                    )
                    text = " ".join(
                        seg.text.strip() for seg in segments if seg.text.strip()
                    ).strip()
                    duration_ms = int((time.perf_counter() - started) * 1000)
                    return {
                        "ok": True,
                        "backend": "faster-whisper",
                        "device": "cpu",
                        "model": self.model_size,
                        "language": getattr(info, "language", lang),
                        "text": text,
                        "duration_ms": duration_ms,
                        "error": None,
                        "fallback_reason": str(exc),
                        "message": "CUDA hatası nedeniyle CPU/int8 ile yazıya döküldü.",
                    }
                except Exception as cpu_exc:
                    exc = cpu_exc
            return {
                "ok": False,
                "text": "",
                "language": lang,
                "error": str(exc),
                "message": f"Ses çözümleme hatası: {exc}",
            }

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        language: str = "tr",
        suffix: str = ".wav",
    ) -> dict[str, Any]:
        """Ham ses verisini geçici dosya üzerinden Faster-Whisper ile yazıya döker."""
        if not audio_bytes:
            return {
                "ok": False,
                "text": "",
                "language": language,
                "duration_ms": 0,
                "error": "empty_audio",
                "message": "Ses verisi boş.",
            }

        ext = suffix if suffix.startswith(".") else f".{suffix}"
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name
            return self.transcribe_file(tmp_path, language=language)
        except Exception as exc:
            return {
                "ok": False,
                "text": "",
                "language": language,
                "duration_ms": 0,
                "error": str(exc),
                "message": f"Geçici ses dosyası oluşturulamadı: {exc}",
            }
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def record_and_transcribe(
        self,
        duration_seconds: float = 5.0,
        language: str = "tr",
        sample_rate: int = 16000,
    ) -> dict[str, Any]:
        """PC mikrofonundan `sounddevice` ile 16kHz mono int16 kayıt alıp çevirir."""
        if sd is None or np is None:
            return {
                "ok": False,
                "text": "",
                "language": language,
                "duration_ms": 0,
                "error": "sounddevice_or_numpy_missing",
                "message": "Mikrofon kaydı için 'sounddevice' ve 'numpy' paketleri kurulu olmalı.",
            }

        mic_ok, _ = self._detect_microphone()
        if not mic_ok:
            return {
                "ok": False,
                "text": "",
                "language": language,
                "duration_ms": 0,
                "error": "microphone_not_found",
                "message": "Kullanılabilir PC mikrofonu bulunamadı.",
            }

        dur = max(1.0, min(30.0, float(duration_seconds)))
        sr = int(sample_rate)
        started = time.perf_counter()
        try:
            frames = int(dur * sr)
            recording = sd.rec(frames, samplerate=sr, channels=1, dtype="int16")
            sd.wait()

            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(np.asarray(recording, dtype=np.int16).tobytes())

            res = self.transcribe_bytes(buf.getvalue(), language=language, suffix=".wav")
            res["duration_ms"] = int((time.perf_counter() - started) * 1000)
            res.setdefault("error", None if res.get("ok") else res.get("message"))
            return res
        except Exception as exc:
            return {
                "ok": False,
                "text": "",
                "language": language,
                "duration_ms": int((time.perf_counter() - started) * 1000),
                "error": str(exc),
                "message": f"Mikrofon kaydı sırasında hata: {exc}",
            }

    def listen_once(self) -> dict[str, Any]:
        """RealtimeSTT varsa canlı dikte, yoksa 5 sn sounddevice kaydı alır."""
        if RealtimeSTT is None:
            return self.record_and_transcribe(duration_seconds=5.0, language=self.language)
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
                "error": None,
                "message": "Dikte alındı.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "text": "",
                "error": str(exc),
                "message": f"Mikrofon dikte hatası: {exc}",
            }
