"""Pillow ile Crimson Lab paletli (komur/mercan/asit yesil) 'GL' monogramli Gece Lena ikonu (.ico) ureticisi."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

DEFAULT_ICON_PATH = Path(__file__).resolve().parent / "assets" / "gece_lena_icon.ico"

# Palet 2 — Crimson Lab tokenlari
CANVAS_CHARCOAL = (9, 8, 10)        # #09080A
SURFACE_1 = (19, 17, 21)            # #131115
CRIMSON_CORAL = (242, 92, 122)      # #F25C7A
CRIMSON_HIGHLIGHT = (255, 130, 156)
CRIMSON_DEEP = (206, 56, 88)
ACID_GREEN = (200, 235, 120)        # #C8EB78
BORDER_SUBTLE = (49, 43, 54)        # #312B36


def _vertical_gradient(
    size: int,
    top_rgb: tuple[int, int, int],
    bottom_rgb: tuple[int, int, int],
) -> Image.Image:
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


def _draw_gl_monogram(size: int) -> Image.Image:
    """Keskin, dengeli geometrik 'GL' monogram maskesi cizer."""
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)

    stroke = int(size * 0.088)
    r = max(2, int(size * 0.018))

    # --- 'G' harfi (sol yari: kusursuz geometrik yay + duz ic kol) ---
    g_box = (
        int(size * 0.145),
        int(size * 0.255),
        int(size * 0.565),
        int(size * 0.745),
    )
    cx = (g_box[0] + g_box[2]) // 2
    cy = (g_box[1] + g_box[3]) // 2

    # 0° (sağ orta) -> 322° (sağ üst) saat yönünde kesintisiz yay (dışarı taşma yok)
    draw.arc(g_box, start=0, end=322, fill=255, width=stroke)
    # 0° üstündeki çok ince birleşimi kapatmak için sağ dikey düz bağlantı + orta yatay kol
    bar_y0 = cy - int(stroke * 0.52)
    bar_y1 = cy + int(stroke * 0.44)
    draw.rounded_rectangle(
        (cx + int(size * 0.01), bar_y0, g_box[2] - 1, bar_y1),
        radius=r,
        fill=255,
    )
    # Sağ orta-alt iç kenarı pürüzsüz doldur (0° -> 22° ark birleşimi)
    draw.rectangle(
        (g_box[2] - stroke, bar_y0 + r, g_box[2] - 1, cy + int(stroke * 0.18)),
        fill=255,
    )

    # --- 'L' harfi (sag yari: yuksek ve temiz geometrik) ---
    l_x0 = int(size * 0.625)
    l_x1 = l_x0 + stroke
    l_y0 = int(size * 0.265)
    l_y1 = int(size * 0.735)
    # Dikey govde
    draw.rounded_rectangle((l_x0, l_y0, l_x1, l_y1), radius=r, fill=255)
    # Alt taban
    draw.rounded_rectangle(
        (l_x0, l_y1 - stroke, int(size * 0.855), l_y1),
        radius=r,
        fill=255,
    )

    return mask


def build_icon_image(size: int = 1024) -> Image.Image:
    """Crimson Lab 'GL' monogram ikon gorseli uretir (#09080A zemin, #F25C7A 'GL', #C8EB78 nokta)."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    pad = int(size * 0.04)
    radius = int(size * 0.21)
    bg_mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(bg_mask)
    mask_draw.rounded_rectangle((pad, pad, size - pad, size - pad), radius=radius, fill=255)

    # Koyu komur arka plan (#09080A / #131115)
    bg_grad = _vertical_gradient(size, SURFACE_1, CANVAS_CHARCOAL)
    canvas.paste(bg_grad, (0, 0), bg_mask)

    # Ustte hafif karanfil mercan ortam isiltisi
    ambient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    amb_draw = ImageDraw.Draw(ambient)
    amb_draw.ellipse(
        (int(size * 0.04), int(-size * 0.16), int(size * 0.96), int(size * 0.50)),
        fill=(*CRIMSON_CORAL, 48),
    )
    ambient = ambient.filter(ImageFilter.GaussianBlur(radius=int(size * 0.085)))
    amb_masked = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    amb_masked.paste(ambient, (0, 0), bg_mask)
    canvas = Image.alpha_composite(canvas, amb_masked)

    # Dis kenara tam oturan mercan -> koyu border cerceve
    border_mask = Image.new("L", (size, size), 0)
    b_draw = ImageDraw.Draw(border_mask)
    stroke = max(4, int(size * 0.024))
    b_draw.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=radius,
        outline=255,
        width=stroke,
    )
    border_grad = _diagonal_gradient(size, CRIMSON_CORAL, BORDER_SUBTLE)
    border_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    border_layer.paste(border_grad, (0, 0), border_mask)
    canvas = Image.alpha_composite(canvas, border_layer)

    # GL monogram maskesi
    glyph_mask = _draw_gl_monogram(size)

    # Yumusak mercan neon isilti
    glow_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow_fill = Image.new("RGBA", (size, size), (*CRIMSON_CORAL, 255))
    glow_layer.paste(glow_fill, (0, 0), glyph_mask)
    glow_blur = glow_layer.filter(ImageFilter.GaussianBlur(radius=int(size * 0.028)))
    r, g, b, a = glow_blur.split()
    a = a.point(lambda val: int(val * 0.45))
    glow_blur = Image.merge("RGBA", (r, g, b, a))
    canvas = Image.alpha_composite(canvas, glow_blur)

    # Keskin karanfil mercan (#F25C7A) 'GL' monogram
    fg_grad = _diagonal_gradient(size, CRIMSON_HIGHLIGHT, CRIMSON_DEEP)
    glyph_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glyph_layer.paste(fg_grad, (0, 0), glyph_mask)
    canvas = Image.alpha_composite(canvas, glyph_layer)

    # Sag ustte zarif asit yesil (#C8EB78) canli durum noktasi + ince halka
    dot_cx = int(size * 0.805)
    dot_cy = int(size * 0.255)
    dot_rad = int(size * 0.044)
    dot_box = (dot_cx - dot_rad, dot_cy - dot_rad, dot_cx + dot_rad, dot_cy + dot_rad)

    dot_glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dg_draw = ImageDraw.Draw(dot_glow)
    dg_draw.ellipse(dot_box, fill=(*ACID_GREEN, 180))
    dot_glow = dot_glow.filter(ImageFilter.GaussianBlur(radius=int(size * 0.02)))
    canvas = Image.alpha_composite(canvas, dot_glow)

    dot_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d_draw = ImageDraw.Draw(dot_layer)
    ring_pad = max(3, int(size * 0.018))
    d_draw.ellipse(
        (dot_box[0] - ring_pad, dot_box[1] - ring_pad, dot_box[2] + ring_pad, dot_box[3] + ring_pad),
        outline=(*ACID_GREEN, 175),
        width=max(2, int(size * 0.010)),
    )
    d_draw.ellipse(dot_box, fill=(*ACID_GREEN, 255))
    canvas = Image.alpha_composite(canvas, dot_layer)

    return canvas


def generate_icon(output_path: str | Path = DEFAULT_ICON_PATH) -> Path:
    """Coklu cozunurluklu Crimson Lab gece_lena_icon.ico dosyasini olusturur."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    base_img = build_icon_image(1024).resize((512, 512), resampling)
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    base_img.save(target, format="ICO", sizes=sizes)
    return target


if __name__ == "__main__":
    path = generate_icon()
    print(f"Gece Lena ikonu olusturuldu: {path}")
