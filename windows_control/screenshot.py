"""Tum ekran goruntusu yakalama ve yeniden boyutlandirma yardimcisi."""

from __future__ import annotations

import io
from typing import Tuple

from PIL import Image, ImageGrab

_MIME_MAP = {
    "jpeg": ("JPEG", "image/jpeg"),
    "jpg": ("JPEG", "image/jpeg"),
    "png": ("PNG", "image/png"),
    "webp": ("WEBP", "image/webp"),
}


def _grab_with_mss() -> Image.Image | None:
    try:
        import mss  # type: ignore[import-not-found]
    except ImportError:
        return None

    try:
        with mss.mss() as sct:
            monitor = sct.monitors[0]
            raw = sct.grab(monitor)
            return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    except Exception:
        return None


def _grab_with_pillow() -> Image.Image:
    try:
        return ImageGrab.grab(all_screens=True)
    except Exception:
        return ImageGrab.grab()


def capture_screen(
    format: str = "jpeg",
    quality: int = 80,
    max_width: int | None = 1920,
) -> Tuple[bytes, str]:
    """Tum ekrani yakalar, gerekirse orantili kucultur ve (bytes, mime_type) dondurur."""
    fmt_key = (format or "jpeg").strip().lower()
    if fmt_key not in _MIME_MAP:
        supported = ", ".join(sorted(_MIME_MAP.keys()))
        raise ValueError(f"Desteklenmeyen format '{format}'. Desteklenenler: {supported}")

    pil_format, mime_type = _MIME_MAP[fmt_key]
    clamped_quality = max(1, min(int(quality), 95))

    image = _grab_with_mss()
    if image is None:
        image = _grab_with_pillow()

    if max_width is not None and max_width > 0 and image.width > max_width:
        ratio = max_width / float(image.width)
        new_height = max(1, int(round(image.height * ratio)))
        resampling = getattr(Image, "Resampling", Image).LANCZOS
        image = image.resize((int(max_width), new_height), resampling)

    if pil_format == "JPEG" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif pil_format == "WEBP" and image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGB")

    buf = io.BytesIO()
    save_kwargs: dict[str, object] = {}
    if pil_format == "JPEG":
        save_kwargs = {"quality": clamped_quality, "optimize": True}
    elif pil_format == "WEBP":
        save_kwargs = {"quality": clamped_quality}
    elif pil_format == "PNG":
        save_kwargs = {"optimize": True}

    image.save(buf, format=pil_format, **save_kwargs)
    return buf.getvalue(), mime_type
