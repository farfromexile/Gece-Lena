"""Gece Lena yapılandırma yükleyici (config.yaml + .env + ortam değişkenleri)."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEV_TOKEN = "gece-lena-dev-token"
DEFAULT_WAKE_WORDS = ["gece", "lena", "gece lena"]
DEFAULT_PERSONA: dict[str, Any] = {
    "name": "Gece Lena",
    "role": "daughter",
    "user_call": "Nihat",
    "user_names": ["Nihat", "Burak"],
    "tone": "sıcak, zeki, sadık, doğal Türkçe",
    "greeting": "Merhaba Nihat, hazırım.",
}


def _load_dotenv_file(env_path: Path) -> None:
    """python-dotenv varsa kullanır, yoksa basit bir .env ayrıştırıcıya düşer."""
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(dotenv_path=env_path, override=False)
        return
    except ImportError:
        pass

    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError as exc:
        logger.warning(".env dosyası okunamadı (%s): %s", env_path, exc)


def _load_yaml_file(config_path: Path) -> dict[str, Any]:
    if not config_path.is_file():
        return {}
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except ImportError:
        logger.warning("PyYAML kurulu değil; varsayılan ayarlar kullanılacak.")
        return {}
    except Exception as exc:
        logger.warning("config.yaml okunamadı (%s): %s", config_path, exc)
        return {}


def _resolve_path(raw: str | Path, base: Path = PROJECT_ROOT) -> Path:
    path = Path(raw)
    if path.is_absolute():
        return path
    return (base / path).resolve()


def _parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "evet", "on"}


@dataclass
class AppConfig:
    """Merkezi uygulama yapılandırması."""

    app_name: str = "Gece Lena"
    version: str = "0.4.0"
    env: str = "development"
    timezone: str = "Europe/Istanbul"
    theme: str = "crimson-lab"

    wake_words: list[str] = field(default_factory=lambda: list(DEFAULT_WAKE_WORDS))
    persona: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_PERSONA))

    host: str = "0.0.0.0"
    port: int = 8787
    cors_origins: list[str] = field(
        default_factory=lambda: ["http://localhost:8787", "http://127.0.0.1:8787"]
    )
    api_token: str = DEFAULT_DEV_TOKEN
    using_default_token: bool = True
    max_upload_mb: int = 15

    project_root: Path = PROJECT_ROOT
    db_path: Path = field(default_factory=lambda: PROJECT_ROOT / "memory" / "data" / "gece_lena.db")
    receipts_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "receipts")

    obsidian_vault_path: Path | None = None
    obsidian_watch_enabled: bool = False
    obsidian_auto_sync: bool = True

    screen_default_format: str = "jpeg"
    screen_default_quality: int = 80
    screen_default_max_width: int | None = 1920

    spotify_client_id: str = ""
    spotify_client_secret: str = ""
    spotify_redirect_uri: str = "http://127.0.0.1:8787/api/spotify/callback"
    spotify_refresh_token: str = ""

    tuya_device_id: str = ""
    tuya_ip: str = ""
    tuya_local_key: str = ""
    tuya_version: float = 3.3

    exile_blog_url: str = "https://exilecyberlabs.com/blog/mcp"
    exile_blog_token: str | None = None

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    adb_serial: str | None = None

    health_default_source: str = "watch8-classic"
    health_stale_seconds: int = 180

    max_concurrent_tasks: int = 4
    command_history_limit: int = 100

    raw: dict[str, Any] = field(default_factory=dict, repr=False)


def load_config(
    config_path: str | Path | None = None,
    env_path: str | Path | None = None,
) -> AppConfig:
    """config.yaml ve .env dosyalarından AppConfig oluşturur."""
    _load_dotenv_file(Path(env_path) if env_path else PROJECT_ROOT / ".env")
    yaml_cfg = _load_yaml_file(
        Path(config_path) if config_path else PROJECT_ROOT / "config.yaml"
    )

    app_sec = yaml_cfg.get("app") or {}
    persona_sec = yaml_cfg.get("persona") or {}
    voice_sec = yaml_cfg.get("voice") or {}
    srv_sec = yaml_cfg.get("server") or {}
    stg_sec = yaml_cfg.get("storage") or {}
    obs_sec = yaml_cfg.get("obsidian") or {}
    scr_sec = yaml_cfg.get("screen") or {}
    int_sec = yaml_cfg.get("integrations") or {}
    hlt_sec = yaml_cfg.get("health") or {}
    orc_sec = yaml_cfg.get("orchestrator") or {}

    sp_sec = int_sec.get("spotify") or {}
    ty_sec = int_sec.get("tuya") or {}
    bl_sec = int_sec.get("exile_blog") or {}
    gm_sec = int_sec.get("gemini") or {}
    adb_sec = int_sec.get("adb") or {}

    env_name = os.getenv("GECE_LENA_ENV", str(app_sec.get("env", "development"))).strip().lower()
    raw_token = os.getenv("GECE_LENA_API_TOKEN") or str(srv_sec.get("api_token") or "")
    raw_token = raw_token.strip()

    using_default_token = False
    if not raw_token:
        if env_name == "production":
            raise RuntimeError(
                "GECE_LENA_API_TOKEN üretim (production) ortamında zorunludur."
            )
        raw_token = DEFAULT_DEV_TOKEN
        using_default_token = True
        logger.warning(
            "GECE_LENA_API_TOKEN tanımlı değil; geliştirme amaçlı varsayılan dev token aktif."
        )

    raw_db = os.getenv("GECE_LENA_DB_PATH") or str(
        stg_sec.get("db_path", "memory/data/gece_lena.db")
    )
    raw_receipts = str(stg_sec.get("receipts_dir", "data/receipts"))

    raw_vault = (
        os.getenv("OBSIDIAN_VAULT_PATH")
        or os.getenv("GECE_LENA_OBSIDIAN_VAULT")
        or str(obs_sec.get("vault_path", ""))
    ).strip()
    vault_path = _resolve_path(raw_vault) if raw_vault else None

    cors_origins = srv_sec.get("cors_origins") or [
        "http://localhost:8787",
        "http://127.0.0.1:8787",
    ]
    if isinstance(cors_origins, str):
        cors_origins = [o.strip() for o in cors_origins.split(",") if o.strip()]

    raw_wake_words = voice_sec.get("wake_words")
    if isinstance(raw_wake_words, list) and raw_wake_words:
        wake_words = [str(w).strip() for w in raw_wake_words if str(w).strip()]
    else:
        wake_words = list(DEFAULT_WAKE_WORDS)

    persona: dict[str, Any] = dict(DEFAULT_PERSONA)
    if isinstance(persona_sec, dict):
        for k, v in persona_sec.items():
            if v is None:
                continue
            if isinstance(v, list):
                cleaned = [str(item).strip() for item in v if str(item).strip()]
                if cleaned:
                    persona[str(k)] = cleaned
            elif str(v).strip():
                persona[str(k)] = str(v).strip()

    tuya_ver_raw = os.getenv("TUYA_PROTOCOL_VERSION") or ty_sec.get("version", 3.3)
    try:
        tuya_ver = float(tuya_ver_raw)
    except (TypeError, ValueError):
        tuya_ver = 3.3

    blog_token = (os.getenv("EXILE_BLOG_MCP_TOKEN") or "").strip() or None
    adb_serial = (os.getenv("ADB_DEVICE_SERIAL") or str(adb_sec.get("serial") or "")).strip() or None

    raw_max_w = scr_sec.get("default_max_width", 1920)
    max_width = int(raw_max_w) if raw_max_w is not None else None

    return AppConfig(
        app_name=str(app_sec.get("name", "Gece Lena")),
        version=str(app_sec.get("version", "0.4.0")),
        env=env_name,
        timezone=str(app_sec.get("timezone", "Europe/Istanbul")),
        theme=str(app_sec.get("theme", "crimson-lab")),
        wake_words=wake_words,
        persona=persona,
        host=os.getenv("GECE_LENA_HOST", str(srv_sec.get("host", "0.0.0.0"))),
        port=int(os.getenv("GECE_LENA_PORT", srv_sec.get("port", 8787))),
        cors_origins=list(cors_origins),
        api_token=raw_token,
        using_default_token=using_default_token,
        max_upload_mb=int(srv_sec.get("max_upload_mb", 15)),
        project_root=PROJECT_ROOT,
        db_path=_resolve_path(raw_db),
        receipts_dir=_resolve_path(raw_receipts),
        obsidian_vault_path=vault_path,
        obsidian_watch_enabled=_parse_bool(
            os.getenv("GECE_LENA_OBSIDIAN_WATCH"),
            _parse_bool(obs_sec.get("watch_enabled", False)),
        ),
        obsidian_auto_sync=_parse_bool(obs_sec.get("auto_sync_on_startup", True), True),
        screen_default_format=str(scr_sec.get("default_format", "jpeg")).lower(),
        screen_default_quality=int(scr_sec.get("default_quality", 80)),
        screen_default_max_width=max_width,
        spotify_client_id=os.getenv("SPOTIFY_CLIENT_ID", "").strip(),
        spotify_client_secret=os.getenv("SPOTIFY_CLIENT_SECRET", "").strip(),
        spotify_redirect_uri=os.getenv(
            "SPOTIFY_REDIRECT_URI",
            str(sp_sec.get("redirect_uri", "http://127.0.0.1:8787/api/spotify/callback")),
        ).strip(),
        spotify_refresh_token=os.getenv("SPOTIFY_REFRESH_TOKEN", "").strip(),
        tuya_device_id=os.getenv("TUYA_DEVICE_ID", "").strip(),
        tuya_ip=(os.getenv("TUYA_DEVICE_IP") or os.getenv("TUYA_IP") or "").strip(),
        tuya_local_key=os.getenv("TUYA_LOCAL_KEY", "").strip(),
        tuya_version=tuya_ver,
        exile_blog_url=os.getenv(
            "EXILE_BLOG_MCP_URL",
            str(bl_sec.get("server_url", "https://exilecyberlabs.com/blog/mcp")),
        ).strip(),
        exile_blog_token=blog_token,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv(
            "GEMINI_MODEL", str(gm_sec.get("model", "gemini-3.5-flash-lite"))
        ).strip(),
        adb_serial=adb_serial,
        health_default_source=str(hlt_sec.get("heart_rate_source_default", "watch8-classic")),
        health_stale_seconds=int(hlt_sec.get("stale_after_seconds", 180)),
        max_concurrent_tasks=int(orc_sec.get("max_concurrent_tasks", 4)),
        command_history_limit=int(orc_sec.get("command_history_limit", 100)),
        raw=yaml_cfg,
    )


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Önbellekli AppConfig örneğini döndürür."""
    return load_config()


def reload_config() -> AppConfig:
    """Yapılandırma önbelleğini temizleyip yeniden yükler."""
    get_config.cache_clear()
    return get_config()
