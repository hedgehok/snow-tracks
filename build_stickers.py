"""Собрать стикеры «Заповедный Гринч» для Telegram из иллюстраций в raw/."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
OUT = ROOT / "stickers_ready"
FONT_PATH = ROOT / "fonts" / "Comfortaa.ttf"

CANVAS = 512
OUTLINE = 11
LIMIT = 512 * 1024

STICKERS = [
    ("01-hello.png", "В Дмитровку!"),
    ("02-skis.png", "Встаю на лыжи"),
    ("03-snowdrift.png", "Ой, сугроб!"),
    ("04-tracks.png", "Кто прошёл?!"),
    ("05-owl.png", "Тихо, сычик!"),
    ("06-solyanka.png", "Пора на солянку!"),
    ("07-frost.png", "Мороз −36 °C!"),
    ("08-boots.png", "Где гамаши?!"),
    ("09-wax.png", "Нагадал журавля!"),
    ("10-ok.png", "Одобрено!"),
    ("11-navigator.png", "Навигатор увёл!"),
    ("12-chicken.png", "45 ножек мои!"),
    ("13-beaver.png", "Бобёр одобряет"),
    ("14-binoculars.png", "Вижу птичку!"),
    ("15-pie.png", "Пирог чур мой!"),
    ("16-nodog.png", "Собакам нельзя!"),
    ("17-book.png", "Это лисица!"),
    ("18-sleep.png", "Умотался на лыжне"),
    ("19-fasting.png", "Постное меню!"),
    ("20-christmas.png", "С Рождеством!"),
]


def remove_background(im):
    """Снять фон, связанный с краями кадра, и прибрать светлую бахрому у меха."""
    im = im.convert("RGBA")
    arr = np.array(im)
    rgb = arr[:, :, :3].astype(np.int16)
    height, width = rgb.shape[:2]
    border = np.concatenate(
        [rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]],
        axis=0,
    )
    bg = np.median(border, axis=0)
    dist = np.sqrt(((rgb - bg) ** 2).sum(axis=2))
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    # В белый снег не заходим: у него уже есть серо-голубая тень, dist больше порога.
    near = (dist <= 28) & (chroma <= 22)
    hard = dist <= 12

    mask = np.zeros((height, width), dtype=bool)
    mask[0] = hard[0]
    mask[-1] = hard[-1]
    mask[:, 0] = hard[:, 0]
    mask[:, -1] = hard[:, -1]

    # Растим маску только по почти белому фону. Цветной мех останавливает рост.
    for _ in range(max(height, width)):
        grown = mask.copy()
        grown[1:] |= mask[:-1]
        grown[:-1] |= mask[1:]
        grown[:, 1:] |= mask[:, :-1]
        grown[:, :-1] |= mask[:, 1:]
        new = grown & near
        if np.array_equal(new, mask):
            break
        mask = new

    alpha = np.where(mask, 0, 255).astype(np.uint8)

    # Мягкий край: пиксели вплотную к вырезу, ещё чуть светлее меха.
    transparent = alpha == 0
    edge = np.zeros_like(transparent)
    edge[1:] |= transparent[:-1]
    edge[:-1] |= transparent[1:]
    edge[:, 1:] |= transparent[:, :-1]
    edge[:, :-1] |= transparent[:, 1:]
    fringe = edge & (dist <= 40) & (chroma <= 26)
    fade = np.clip((dist - 12) / 28, 0, 1)
    alpha[fringe] = np.minimum(alpha[fringe], (fade[fringe] * 255).astype(np.uint8))

    # Снять белый ореол, который jpg оставляет на полупрозрачном крае.
    semi = (alpha > 0) & (alpha < 250)
    if np.any(semi):
        cover = (alpha[semi].astype(np.float32) / 255.0)[:, None]
        color = rgb[semi].astype(np.float32)
        unmixed = (color - bg * (1.0 - cover)) / np.maximum(cover, 0.08)
        rgb[semi] = np.clip(unmixed, 0, 255)

    pale = edge & (alpha > 0) & (chroma <= 16) & (rgb.min(axis=2) >= 242)
    alpha[pale] = 0

    out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), alpha])
    return Image.fromarray(out, "RGBA")


def trim(im, pad=2):
    bbox = im.getbbox()
    if not bbox:
        return im
    left, top, right, bottom = bbox
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(im.width, right + pad)
    bottom = min(im.height, bottom + pad)
    return im.crop((left, top, right, bottom))


def fit_font(text, max_width, stroke):
    low, high = 20, 58
    best = ImageFont.truetype(str(FONT_PATH), low)
    best.set_variation_by_axes([700])
    while low <= high:
        size = (low + high) // 2
        font = ImageFont.truetype(str(FONT_PATH), size)
        font.set_variation_by_axes([700])
        bbox = font.getbbox(text, stroke_width=stroke)
        width = bbox[2] - bbox[0]
        if width <= max_width:
            best = font
            low = size + 1
        else:
            high = size - 1
    return best


def draw_caption(canvas, text):
    stroke = 5
    font = fit_font(text, CANVAS - 28, stroke)
    bbox = font.getbbox(text, stroke_width=stroke)
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    x = (CANVAS - width) // 2 - bbox[0]
    y = CANVAS - 12 - height - bbox[1]
    draw = ImageDraw.Draw(canvas)
    # Сначала белый ореол, потом тёмная обводка и светлая заливка.
    draw.text((x, y), text, font=font, fill=(255, 252, 246, 255), stroke_width=stroke + 3, stroke_fill=(255, 255, 255, 255))
    draw.text((x, y), text, font=font, fill=(255, 250, 242, 255), stroke_width=stroke, stroke_fill=(24, 42, 34, 255))


def add_outline_and_shadow(subject):
    alpha = subject.getchannel("A")
    kernel = OUTLINE * 2 + 1
    dilated = alpha.filter(ImageFilter.MaxFilter(kernel))
    shadow_mask = dilated.filter(ImageFilter.GaussianBlur(4))
    shadow_mask = shadow_mask.point(lambda value: int(value * 0.38))

    shadow = Image.new("RGBA", subject.size, (16, 28, 40, 255))
    shadow.putalpha(shadow_mask)
    shifted = Image.new("RGBA", subject.size, (0, 0, 0, 0))
    shifted.paste(shadow, (0, 4), shadow)

    plate = Image.new("RGBA", subject.size, (255, 255, 255, 255))
    plate.putalpha(dilated)

    composed = Image.new("RGBA", subject.size, (0, 0, 0, 0))
    composed.alpha_composite(shifted)
    composed.alpha_composite(plate)
    composed.alpha_composite(subject)
    return composed


def compose(source, caption):
    cut = trim(remove_background(source))
    text_band = 84
    margin = OUTLINE + 8
    max_w = CANVAS - margin * 2
    max_h = CANVAS - margin - text_band
    scale = min(max_w / cut.width, max_h / cut.height)
    resized = cut.resize(
        (max(1, int(cut.width * scale)), max(1, int(cut.height * scale))),
        Image.Resampling.LANCZOS,
    )
    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    x = (CANVAS - resized.width) // 2
    y = margin + (max_h - resized.height) // 2
    canvas.alpha_composite(resized, (x, y))
    canvas = add_outline_and_shadow(canvas)
    draw_caption(canvas, caption)
    return canvas


def save_limited(im, path):
    im.save(path, "PNG", optimize=True, compress_level=9)
    if path.stat().st_size <= LIMIT:
        return
    rgb = im.convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT).convert("RGB")
    smaller = rgb.convert("RGBA")
    smaller.putalpha(im.getchannel("A"))
    smaller.save(path, "PNG", optimize=True, compress_level=9)


def main():
    if not FONT_PATH.exists():
        raise SystemExit(f"Нет шрифта: {FONT_PATH}")
    OUT.mkdir(exist_ok=True)
    for name, caption in STICKERS:
        source_path = RAW / name
        if not source_path.exists():
            raise SystemExit(f"Нет исходника: {source_path}")
        sticker = compose(Image.open(source_path), caption)
        if sticker.size != (CANVAS, CANVAS):
            raise SystemExit(f"{name}: размер {sticker.size}, нужен 512x512")
        target = OUT / name
        save_limited(sticker, target)
        size_kb = target.stat().st_size / 1024
        print(f"{name}: {size_kb:.0f} КБ — {caption}")
        if target.stat().st_size >= LIMIT:
            raise SystemExit(f"{name} всё ещё тяжелее 512 КБ")


if __name__ == "__main__":
    main()
