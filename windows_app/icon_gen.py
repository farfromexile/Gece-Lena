"""Pillow ile Gece Lena resmi uygulama ikonu (icon.jpeg / assets/gece_lena_logo.png) .ico ureticisi."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ICON_PATH = Path(__file__).resolve().parent / "assets" / "gece_lena_icon.ico"
DEFAULT_SOURCE_CANDIDATES: tuple[Path, ...] = (
    PROJECT_ROOT / "assets" / "gece_lena_logo.png",
    PROJECT_ROOT / "icon.jpeg",
)
ICON_SIZES: list[tuple[int, int]] = [
    (16, 16),
    (24, 24),
    (32, 32),
    (48, 48),
    (64, 64),
    (128, 128),
    (256, 256),
]


def _resolve_default_source() -> Path:
    for candidate in DEFAULT_SOURCE_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "Resmi ikon kaynagi bulunamadi: "
        + ", ".join(str(p) for p in DEFAULT_SOURCE_CANDIDATES)
    )


def build_squircle_icon_image(
    source_path: str | Path | None = None,
    output_size: int = 512,
    corner_radius_ratio: float = 0.18,
) -> Image.Image:
    """Kare 1:1 ikon gorselini kirpmadan zarif squircle RGBA maskeyle hazirlar."""
    src = Path(source_path) if source_path is not None else _resolve_default_source()
    resampling = getattr(Image, "Resampling", Image).LANCZOS

    with Image.open(src) as raw:
        im = raw.convert("RGBA")

    w, h = im.size
    if w != h:
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        im = im.crop((left, top, left + side, top + side))

    work_size = max(output_size * 2, 1024)
    resized = im.resize((work_size, work_size), resampling)

    mask = Image.new("L", (work_size, work_size), 0)
    draw = ImageDraw.Draw(mask)
    radius = int(round(work_size * corner_radius_ratio))
    draw.rounded_rectangle((0, 0, work_size - 1, work_size - 1), radius=radius, fill=255)

    canvas = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    canvas.paste(resized, (0, 0), mask)
    return canvas.resize((output_size, output_size), resampling)


def generate_icon(
    output_path: str | Path = DEFAULT_ICON_PATH,
    source_path: str | Path | None = None,
    corner_radius_ratio: float = 0.18,
) -> Path:
    """Coklu cozunurluklu (16, 24, 32, 48, 64, 128, 256) gece_lena_icon.ico dosyasini olusturur."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    src = Path(source_path) if source_path is not None else _resolve_default_source()

    base_img = build_squircle_icon_image(
        source_path=src,
        output_size=512,
        corner_radius_ratio=corner_radius_ratio,
    )
    base_img.save(target, format="ICO", sizes=ICON_SIZES)
    return target


if __name__ == "__main__":
    path = generate_icon()
    print(f"Gece Lena ikonu olusturuldu: {path}")
