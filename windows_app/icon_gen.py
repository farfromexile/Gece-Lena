"""Pillow ile koyu zeminli zumrut/cyan 'F' harfli Fiyakali ikonu (.ico) ureticisi."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

DEFAULT_ICON_PATH = Path(__file__).resolve().parent / "assets" / "fiyakali_icon.ico"


def _vertical_gradient(size: int, top_rgb: tuple[int, int, int], bottom_rgb: tuple[int, int, int]) -> Image.Image:
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 255))
    pixels = grad.load()
    denom = max(1, size - 1)
    for y in range(size):
        t = y / denom
        r = int(round(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * t))
        g = int(round(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * t))
        b = int(round(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * t))
        for x in range(size):
            pixels[x, y] = (r, g, b, 255)
    return grad


def _diagonal_gradient(
    size: int,
    start_rgb: tuple[int, int, int],
    end_rgb: tuple[int, int, int],
) -> Image.Image:
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pixels = grad.load()
    denom = max(1, (size - 1) * 2)
    for y in range(size):
        for x in range(size):
            t = (x + y) / denom
            r = int(round(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * t))
            g = int(round(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * t))
            b = int(round(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * t))
            pixels[x, y] = (r, g, b, 255)
    return grad


def build_icon_image(size: int = 512) -> Image.Image:
    """512x512 cozunurlukte koyu zeminli zumrut/cyan 'F' ikon gorseli uretir."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Dis yuvarlatilmis kare maskesi
    pad = int(size * 0.04)
    radius = int(size * 0.22)
    bg_mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(bg_mask)
    mask_draw.rounded_rectangle((pad, pad, size - pad, size - pad), radius=radius, fill=255)

    # Koyu obsidyen arka plan gradyani
    bg_grad = _vertical_gradient(size, (14, 24, 30), (6, 11, 16))
    canvas.paste(bg_grad, (0, 0), bg_mask)

    # Ic ustten hafif zumrut isilti (ambient radial-like glow)
    ambient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    amb_draw = ImageDraw.Draw(ambient)
    amb_draw.ellipse(
        (int(size * 0.08), int(-size * 0.12), int(size * 0.92), int(size * 0.56)),
        fill=(16, 185, 129, 44),
    )
    ambient = ambient.filter(ImageFilter.GaussianBlur(radius=int(size * 0.09)))
    amb_masked = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    amb_masked.paste(ambient, (0, 0), bg_mask)
    canvas = Image.alpha_composite(canvas, amb_masked)

    # Ince zumrut -> cyan cerceve
    border_mask = Image.new("L", (size, size), 0)
    b_draw = ImageDraw.Draw(border_mask)
    stroke = max(3, int(size * 0.022))
    b_draw.rounded_rectangle(
        (pad + stroke // 2, pad + stroke // 2, size - pad - stroke // 2, size - pad - stroke // 2),
        radius=max(1, radius - stroke // 2),
        outline=255,
        width=stroke,
    )
    accent_grad = _diagonal_gradient(size, (16, 185, 129), (6, 182, 212))
    border_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    border_layer.paste(accent_grad, (0, 0), border_mask)
    canvas = Image.alpha_composite(canvas, border_layer)

    # Geometrik kalin 'F' harfi maskesi
    glyph_mask = Image.new("L", (size, size), 0)
    g_draw = ImageDraw.Draw(glyph_mask)
    bar_r = int(size * 0.026)

    # Dikey govde
    stem = (int(size * 0.30), int(size * 0.21), int(size * 0.43), int(size * 0.80))
    # Ust yatay kol (hafif uzatilmis ve keskin/modern)
    top_bar = (int(size * 0.30), int(size * 0.21), int(size * 0.74), int(size * 0.335))
    # Orta yatay kol
    mid_bar = (int(size * 0.30), int(size * 0.46), int(size * 0.65), int(size * 0.575))

    g_draw.rounded_rectangle(stem, radius=bar_r, fill=255)
    g_draw.rounded_rectangle(top_bar, radius=bar_r, fill=255)
    g_draw.rounded_rectangle(mid_bar, radius=bar_r, fill=255)

    # Kucuk cyan aksan noktasi (Fiyakali dijital imza)
    dot_x0 = int(size * 0.655)
    dot_y0 = int(size * 0.655)
    dot_x1 = int(size * 0.745)
    dot_y1 = int(size * 0.745)
    g_draw.ellipse((dot_x0, dot_y0, dot_x1, dot_y1), fill=255)

    # Harf arkasina yumusak neon parilti
    glow_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow_fill = _diagonal_gradient(size, (16, 185, 129), (34, 211, 238))
    glow_layer.paste(glow_fill, (0, 0), glyph_mask)
    glow_blur = glow_layer.filter(ImageFilter.GaussianBlur(radius=int(size * 0.032)))
    # Parilti yogunlugunu dengeli tut
    r, g, b, a = glow_blur.split()
    a = a.point(lambda val: int(val * 0.55))
    glow_blur = Image.merge("RGBA", (r, g, b, a))
    canvas = Image.alpha_composite(canvas, glow_blur)

    # Keskin parlak zumrut -> cyan 'F' harfi
    fg_grad = _diagonal_gradient(size, (52, 211, 153), (34, 211, 238))
    glyph_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glyph_layer.paste(fg_grad, (0, 0), glyph_mask)
    canvas = Image.alpha_composite(canvas, glyph_layer)

    return canvas


def generate_icon(output_path: str | Path = DEFAULT_ICON_PATH) -> Path:
    """Coklu cozunurluklu fiyakali_icon.ico dosyasini olusturur ve yolunu dondurur."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    base_img = build_icon_image(512)
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    base_img.save(target, format="ICO", sizes=sizes)
    return target


if __name__ == "__main__":
    path = generate_icon()
    print(f"Ikon olusturuldu: {path}")
