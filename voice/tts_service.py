"""RealtimeTTS / yerel Windows SAPI yedekli metin-ses (TTS) sarmalayıcısı.

Öncelik sırası: `RealtimeTTS` -> `pyttsx3` -> Windows yerleşik SAPI
(`System.Speech.Synthesis.SpeechSynthesizer` / PowerShell). Böylece ek
paket kurulmadan da Windows üzerinde temel sesli yanıt alınabilir.
"""

from __future__ import annotations

import os
import subprocess
from typing import Any

try:
    import RealtimeTTS  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    RealtimeTTS = None

try:
    import pyttsx3  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    pyttsx3 = None


class TTSService:
    """Metinden konuşmaya dönüştürme servisi."""

    def __init__(self, prefer_realtime: bool = True, rate: int = 0) -> None:
        self.prefer_realtime = prefer_realtime
        self.rate = max(-10, min(10, int(rate)))
        self._stream: Any = None
        self._sapi_proc: subprocess.Popen[str] | None = None

    def get_status(self) -> dict[str, Any]:
        """Kullanılabilir TTS arka uçlarını raporlar."""
        is_windows = os.name == "nt"
        if self.prefer_realtime and RealtimeTTS is not None:
            active = "realtimetts"
        elif pyttsx3 is not None:
            active = "pyttsx3"
        elif is_windows:
            active = "windows-sapi"
        else:
            active = None

        return {
            "ok": True,
            "tts_ready": active is not None,
            "active_backend": active,
            "realtimetts_installed": RealtimeTTS is not None,
            "pyttsx3_installed": pyttsx3 is not None,
            "windows_sapi_available": is_windows,
            "message": (
                f"TTS kullanıma hazır (arka uç: {active})."
                if active
                else "Kullanılabilir TTS arka ucu bulunamadı."
            ),
        }

    def speak(self, text: str, async_mode: bool = True) -> dict[str, Any]:
        """Verilen metni sesli olarak okur."""
        cleaned = (text or "").strip()
        if not cleaned:
            return {
                "ok": False,
                "error": "empty_text",
                "message": "Seslendirilecek metin boş olamaz.",
            }

        if self.prefer_realtime and RealtimeTTS is not None:
            try:
                if self._stream is None:
                    engine = RealtimeTTS.SystemEngine()
                    self._stream = RealtimeTTS.TextToAudioStream(engine)
                self._stream.feed(cleaned)
                if async_mode:
                    self._stream.play_async()
                else:
                    self._stream.play()
                return {
                    "ok": True,
                    "backend": "realtimetts",
                    "async_mode": async_mode,
                    "message": "Metin RealtimeTTS ile seslendirildi.",
                }
            except Exception as exc:
                return {
                    "ok": False,
                    "error": "realtimetts_error",
                    "detail": str(exc),
                    "message": f"RealtimeTTS hatası: {exc}",
                }

        if pyttsx3 is not None:
            try:
                engine = pyttsx3.init()
                engine.say(cleaned)
                engine.runAndWait()
                return {
                    "ok": True,
                    "backend": "pyttsx3",
                    "async_mode": False,
                    "message": "Metin pyttsx3 ile seslendirildi.",
                }
            except Exception as exc:
                return {
                    "ok": False,
                    "error": "pyttsx3_error",
                    "detail": str(exc),
                    "message": f"pyttsx3 hatası: {exc}",
                }

        if os.name == "nt":
            # PowerShell System.Speech enjeksiyona kapalı ortam değişkeni üzerinden metni okur.
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$tr = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'tr*' } | Select-Object -First 1; "
                "if ($tr) { $s.SelectVoice($tr.VoiceInfo.Name) }; "
                f"$s.Rate = {self.rate}; "
                "$s.Speak($env:GECE_LENA_TTS_TEXT)"
            )
            env = os.environ.copy()
            env["GECE_LENA_TTS_TEXT"] = cleaned
            try:
                if async_mode:
                    self._sapi_proc = subprocess.Popen(
                        ["powershell", "-NoProfile", "-Command", ps_script],
                        env=env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        text=True,
                    )
                    return {
                        "ok": True,
                        "backend": "windows-sapi",
                        "async_mode": True,
                        "pid": self._sapi_proc.pid,
                        "message": "Metin Windows SAPI ile arka planda seslendiriliyor.",
                    }
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                ok = proc.returncode == 0
                return {
                    "ok": ok,
                    "backend": "windows-sapi",
                    "async_mode": False,
                    "stderr": proc.stderr.strip(),
                    "message": (
                        "Metin Windows SAPI ile seslendirildi."
                        if ok
                        else f"Windows SAPI hatası: {proc.stderr.strip()}"
                    ),
                }
            except Exception as exc:
                return {
                    "ok": False,
                    "error": "windows_sapi_error",
                    "detail": str(exc),
                    "message": f"Windows SAPI çalıştırılamadı: {exc}",
                }

        return {
            "ok": False,
            "error": "tts_unavailable",
            "message": "Bu sistemde kullanılabilir TTS motoru yok.",
        }

    def stop(self) -> dict[str, Any]:
        """Devam eden konuşma çıktısını durdurur."""
        stopped = False
        if self._stream is not None:
            try:
                self._stream.stop()
                stopped = True
            except Exception:
                pass
        if self._sapi_proc is not None and self._sapi_proc.poll() is None:
            try:
                self._sapi_proc.terminate()
                stopped = True
            except Exception:
                pass
            self._sapi_proc = None
        return {
            "ok": True,
            "stopped": stopped,
            "message": "Seslendirme durduruldu." if stopped else "Aktif seslendirme yok.",
        }
