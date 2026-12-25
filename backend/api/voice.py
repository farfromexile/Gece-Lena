"""Lokal ses (RTX 3060 Faster-Whisper STT & Windows SAPI TTS) uçları."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.models.schemas import VoiceRecordRequest, VoiceSpeakRequest
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["voice"])


def _get_stt_service(state: AppState) -> Any:
    stt = getattr(state, "stt_service", None)
    if stt is not None:
        return stt
    try:
        from voice import stt_service as stt_mod  # type: ignore

        cls = getattr(stt_mod, "STTService", None) or getattr(stt_mod, "SttService", None)
        if callable(cls):
            instance = cls()
            state.stt_service = instance
            return instance
        return stt_mod
    except Exception:
        return None


def _get_tts_service(state: AppState) -> Any:
    tts = getattr(state, "tts_service", None)
    if tts is not None:
        return tts
    try:
        from voice import tts_service as tts_mod  # type: ignore

        cls = getattr(tts_mod, "TTSService", None) or getattr(tts_mod, "TtsService", None)
        if callable(cls):
            instance = cls()
            state.tts_service = instance
            return instance
        return tts_mod
    except Exception:
        return None


def _call_get_status(service: Any) -> dict[str, Any]:
    if service is None:
        return {}
    fn = getattr(service, "get_status", None) or getattr(service, "status", None)
    if callable(fn):
        try:
            res = fn()
            return res if isinstance(res, dict) else {}
        except Exception as exc:
            return {"error": str(exc)}
    return {}


@router.get("/status")
async def voice_status_endpoint(
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Lokal STT/TTS motoru ve mikrofon durumunu döndürür."""
    stt = _get_stt_service(state)
    tts = _get_tts_service(state)

    stt_info = await asyncio.to_thread(_call_get_status, stt)
    tts_info = await asyncio.to_thread(_call_get_status, tts)

    stt_ready = bool(
        stt_info.get("stt_ready")
        if "stt_ready" in stt_info
        else stt_info.get("ready", stt_info.get("available", False))
    )
    tts_ready = bool(
        tts_info.get("tts_ready")
        if "tts_ready" in tts_info
        else tts_info.get("ready", tts_info.get("available", tts_info.get("sapi_available", False)))
    )

    return {
        "ok": True,
        "stt_ready": stt_ready,
        "tts_ready": tts_ready,
        "device": str(stt_info.get("device") or "cpu"),
        "model": str(stt_info.get("model") or "small"),
        "mic_available": bool(stt_info.get("mic_available", False)),
        "mic_name": stt_info.get("mic_name"),
    }


@router.post("/record")
async def voice_record_endpoint(
    payload: VoiceRecordRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """PC mikrofonundan belirtilen süre kayıt alıp Faster-Whisper ile Türkçe yazıya döker."""
    stt = _get_stt_service(state)
    fn = getattr(stt, "record_and_transcribe", None) if stt is not None else None
    if not callable(fn):
        raise HTTPException(
            status_code=503,
            detail="voice.stt_service.record_and_transcribe kullanılamıyor.",
        )

    result = await asyncio.to_thread(fn, payload.duration_seconds, payload.language)
    if not isinstance(result, dict):
        result = {"ok": True, "text": str(result), "language": payload.language}

    await state.event_bus.publish(
        "voice.dictated",
        {"ok": bool(result.get("ok", False)), "text": result.get("text", "")},
        source="voice",
    )
    return result


@router.post("/transcribe")
async def voice_transcribe_endpoint(
    request: Request,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """İstemciden (Android / masaüstü) yüklenen ses dosyasını Faster-Whisper ile çevirir."""
    stt = _get_stt_service(state)
    fn = getattr(stt, "transcribe_bytes", None) if stt is not None else None
    if not callable(fn):
        raise HTTPException(
            status_code=503,
            detail="voice.stt_service.transcribe_bytes kullanılamıyor.",
        )

    content_type = request.headers.get("content-type", "").lower()
    audio_bytes: bytes = b""
    language = "tr"

    if "multipart/form-data" in content_type:
        try:
            form = await request.form()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Form verisi okunamadı: {exc}") from exc
        if form.get("language"):
            language = str(form.get("language")).strip() or "tr"
        upload = form.get("file") or form.get("audio")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(status_code=400, detail="'file' ses dosyası alanı zorunludur.")
        audio_bytes = await upload.read()
    else:
        audio_bytes = await request.body()
        lang_q = request.query_params.get("language")
        if lang_q:
            language = lang_q.strip() or "tr"

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Boş ses verisi gönderildi.")

    result = await asyncio.to_thread(fn, audio_bytes, language)
    if not isinstance(result, dict):
        result = {"ok": True, "text": str(result), "language": language}

    await state.event_bus.publish(
        "voice.transcribed",
        {"ok": bool(result.get("ok", False)), "text": result.get("text", "")},
        source="voice",
    )
    return result


@router.post("/speak")
async def voice_speak_endpoint(
    payload: VoiceSpeakRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Verilen metni PC hoparlöründen Türkçe sesli (TTS) okur."""
    tts = _get_tts_service(state)
    fn = getattr(tts, "speak", None) if tts is not None else None
    if not callable(fn):
        raise HTTPException(
            status_code=503,
            detail="voice.tts_service.speak kullanılamıyor.",
        )

    result = await asyncio.to_thread(fn, payload.text)
    if not isinstance(result, dict):
        result = {"ok": bool(result), "text": payload.text}

    await state.event_bus.publish(
        "voice.spoken",
        {"ok": bool(result.get("ok", False)), "length": len(payload.text)},
        source="voice",
    )
    return result
