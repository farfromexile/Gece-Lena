"""Pillow ile Gece Lena resmi Konsept 1 (Nocturne Crescent Monogram) ikonu (.ico) ureticisi."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

DEFAULT_ICON_PATH = Path(__file__).resolve().parent / "assets" / "gece_lena_icon.ico"
CONCEPT1_SOURCE_PATH = Path(
    r"C:\Users\exile\.gemini\antigravity\brain\8ef0e3c1-8bac-4a7e-a89a-2411d627630c"
    r"\gece_lena_concept1_nocturne_crescent_monogram_1798170880837.jpg"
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


def build_concept1_icon_image(
    source_path: str | Path = CONCEPT1_SOURCE_PATH,
    crop_ratio: float = 0.22,
    output_size: int = 512,
    corner_radius_ratio: float = 0.18,
) -> Image.Image:
    """Konsept 1 gorselini merkezleyip hafif ic kirparak yuvarlatilmis RGBA ikon olusturur."""
    src = Path(source_path)
    resampling = getattr(Image, "Resampling", Image).LANCZOS

    with Image.open(src) as raw:
        im = raw.convert("RGBA")

    w, h = im.size
    side = min(w, h)
    # Gorselin parlak monogram sinirlarini bul (kose gurultusunu yok saymak icin esik=60)
    bw = im.convert("L").point(lambda x: 255 if x > 60 else 0)
    bbox = bw.getbbox()
    if bbox is not None:
        cx = (bbox[0] + bbox[2]) // 2
        cy = (bbox[1] + bbox[3]) // 2
    else:
        cx, cy = w // 2, h // 2

    cropped_side = int(round(side * (1.0 - 2.0 * crop_ratio)))
    half = max(1, cropped_side // 2)
    left = max(0, min(w - cropped_side, cx - half))
    top = max(0, min(h - cropped_side, cy - half))
    cropped = im.crop((left, top, left + cropped_side, top + cropped_side))

    # 1024px uzerinde supersampled maske ile puruzsuz kose yuvarlama
    work_size = max(output_size * 2, 1024)
    resized = cropped.resize((work_size, work_size), resampling)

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
    crop_ratio: float = 0.22,
) -> Path:
    """Coklu cozunurluklu (16, 24, 32, 48, 64, 128, 256) gece_lena_icon.ico dosyasini olusturur."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    candidate_src = Path(source_path) if source_path is not None else CONCEPT1_SOURCE_PATH
    if not candidate_src.is_file():
        repo_logo = Path(__file__).resolve().parent.parent / "assets" / "gece_lena_logo.png"
        if repo_logo.is_file():
            candidate_src = repo_logo

    if not candidate_src.is_file():
        raise FileNotFoundError(f"Konsept 1 kaynak logo bulunamadi: {candidate_src}")

    base_img = build_concept1_icon_image(candidate_src, crop_ratio=crop_ratio, output_size=512)
    base_img.save(target, format="ICO", sizes=ICON_SIZES)
    return target


if __name__ == "__main__":
    path = generate_icon()
    print(f"Konsept 1 Gece Lena ikonu olusturuldu: {path}")
