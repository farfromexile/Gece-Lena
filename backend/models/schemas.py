"""Gece Lena API istek/yanıt Pydantic v2 şemaları."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# === Komut Uçları ===
class LaunchCommandRequest(BaseModel):
    app_name: str = Field(..., min_length=1, description="Hedef uygulama adı veya takma ad")
    query: str | None = Field(default=None, description="Opsiyonel arama/URL parametresi")
    dry_run: bool = Field(default=False, description="True ise gerçek süreç başlatmadan önizleme döner")


class TerminalCommandRequest(BaseModel):
    command: str = Field(..., min_length=1, description="Çalıştırılacak PowerShell komutu")
    timeout: int = Field(default=30, ge=1, le=300)
    dry_run: bool = Field(default=False)


class LightCommandRequest(BaseModel):
    action: Literal["power", "brightness", "color", "status"] = "status"
    on: bool | None = None
    level: int | None = Field(default=None, ge=0, le=100)
    r: int | None = Field(default=None, ge=0, le=255)
    g: int | None = Field(default=None, ge=0, le=255)
    b: int | None = Field(default=None, ge=0, le=255)


class SpotifyCommandRequest(BaseModel):
    action: Literal["play", "pause", "next", "prev", "volume", "track", "status"] = "status"
    query: str | None = None
    volume: int | None = Field(default=None, ge=0, le=100)


class BlogCommandRequest(BaseModel):
    action: Literal["prepare", "publish"] = "prepare"
    repo_path: str | None = None
    title: str | None = None
    body: str | None = None
    category: str | None = None
    publish: bool = False


class AdbCommandRequest(BaseModel):
    action: Literal["list", "list_devices", "launch_app", "send_text", "screencap"] = "list_devices"
    package: str | None = None
    text: str | None = None
    serial: str | None = None


# === Ekran Analizi ===
class ScreenAnalyzeRequest(BaseModel):
    question: str = Field(default="Ekranda ne var? Kısa ve net özetle.")
    format: Literal["jpeg", "png", "webp"] = "jpeg"
    quality: int = Field(default=80, ge=10, le=100)
    max_width: int | None = Field(default=1920, ge=320, le=7680)
    image_base64: str | None = Field(
        default=None, description="Boş bırakılırsa anlık PC ekran görüntüsü alınır"
    )
    mime_type: str = "image/jpeg"


# === Araştırma ===
class ResearchCreateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=500, description="Araştırılacak konu")
    context: str | None = Field(default=None, description="İsteğe bağlı ek bağlam")


# === Sağlık / Nabız ===
class HeartRateRequest(BaseModel):
    bpm: int = Field(..., ge=25, le=260, description="Dakikadaki kalp atış sayısı")
    source_device: str = Field(default="watch8-classic", max_length=100)
    recorded_at: str | None = Field(default=None, description="ISO-8601 zaman damgası")


# === Harcama ===
class ExpenseJsonRequest(BaseModel):
    text: str | None = Field(default=None, description="Doğal dilde harcama metni")
    amount: float | None = Field(default=None, gt=0)
    merchant: str | None = None
    category: str = "genel"
    currency: str = "TRY"
    date: str | None = None
    note: str = ""
    source: str = "text"
    image_base64: str | None = None
    mime_type: str = "image/jpeg"


# === Hafıza / Aktif Gerçekler ===
class FactCreateRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=120)
    key: str = Field(..., min_length=1, max_length=120)
    value: Any
    source: str = "user"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    reason: str | None = None


class OpinionChangeRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=120)
    key: str = Field(..., min_length=1, max_length=120)
    new_value: Any
    reason: str | None = None
    source: str = "user"


# === Ses / Dikte / TTS ===
class VoiceRecordRequest(BaseModel):
    duration_seconds: float = Field(default=5.0, ge=1.0, le=60.0)
    language: str = Field(default="tr", min_length=2, max_length=10)


class VoiceSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


# === Sohbet (Gece Lena Chat Engine) ===
class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    speak_reply: bool = False
    include_screen: bool = False
    source: str = Field(default="desktop", max_length=40)


# === WebSocket Komut Mesajı ===
class WsCommandMessage(BaseModel):
    type: str = "command"
    action: str
    params: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None
