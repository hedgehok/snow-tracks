"""Собрать HD-наклейки 1024×1024 для печати из исходников raw/."""

import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

from build_stickers import FONT_PATH, STICKERS as OLD_STICKERS, trim
from build_stickers_new import STICKERS as NEW_STICKERS, WRAPS

ROOT = Path(__file__).resolve().parent
RAW_OLD = ROOT / "raw"
RAW_NEW = ROOT / "raw" / "new"
OUT = ROOT / "stickers_print_hd"

# Telegram-холст 512, печать — ровно вдвое больше.
SCALE = 2
CANVAS = 512 * SCALE
OUTLINE = 11 * SCALE
STROKE = 5 * SCALE
HALO = STROKE + 3 * SCALE
SHADOW_BLUR = 4 * SCALE
SHADOW_OFFSET = 4 * SCALE
FONT_MIN = 20 * SCALE
FONT_MAX = 58 * SCALE
TEXT_SIDE = 28 * SCALE
CAPTION_BOTTOM = 12 * SCALE
WRAP_GAP = 4 * SCALE
WRAP_BOTTOM = 10 * SCALE
WRAP_EXTRA = 22 * SCALE
MARGIN = OUTLINE + 8 * SCALE
TEXT_BAND = 84 * SCALE
TRIM_PAD = 2 * SCALE
# Белый зазор вокруг рисунка и подписи: на печати 5 см это не меньше 3 мм до линии реза.
PLATE_PAD = 70
PLATE_RADIUS = 70
BRIDGE_WIDTH = 360
BRIDGE_RATIO = 0.70
EDGE_SAFE = 2
SAFE_PAD_PX = int(math.ceil(3.2 * CANVAS / 50.0))
# В исходниках уже есть белая обводка стикера: на печати она даёт лишний внутренний контур.
OUTLINE_TARGETS = {
    "09-wax.png",
    "10-ok.png",
    "14-binoculars.png",
    "15-pie.png",
    "06_horosho_kak.png",
    "07_ne_ponyal_flamingo.png",
    "10_klass.png",
    "11_nichego_ne_ponyal.png",
    "16_ukral_rozhdestvo.png",
    "17_izuchayu_ptits.png",
    "18_etogo_ne_videli.png",
    "22_pokazhite_sycha.png",
}


def remove_background(im):
    """Та же вырезка, что в Telegram-пайплайне, но заливка фона через scipy."""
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
    near = (dist <= 28) & (chroma <= 22)
    hard = dist <= 12

    seeds = np.zeros((height, width), dtype=bool)
    seeds[0] = hard[0] & near[0]
    seeds[-1] = hard[-1] & near[-1]
    seeds[:, 0] = hard[:, 0] & near[:, 0]
    seeds[:, -1] = hard[:, -1] & near[:, -1]
    mask = ndimage.binary_propagation(seeds, mask=near)

    alpha = np.where(mask, 0, 255).astype(np.uint8)

    transparent = alpha == 0
    edge = np.zeros_like(transparent)
    edge[1:] |= transparent[:-1]
    edge[:-1] |= transparent[1:]
    edge[:, 1:] |= transparent[:, :-1]
    edge[:, :-1] |= transparent[:, 1:]
    fringe = edge & (dist <= 40) & (chroma <= 26)
    fade = np.clip((dist - 12) / 28, 0, 1)
    alpha[fringe] = np.minimum(alpha[fringe], (fade[fringe] * 255).astype(np.uint8))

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


def opaque_std(lum, opaque, size=5):
    w = opaque.astype(np.float32)
    lum_o = lum * w
    denom = np.maximum(ndimage.uniform_filter(w, size=size), 1e-3)
    mean = ndimage.uniform_filter(lum_o, size=size) / denom
    mean2 = ndimage.uniform_filter(lum_o * lum, size=size) / denom
    return np.sqrt(np.maximum(mean2 - mean * mean, 0))


def peel_from_edge(alpha, candidate):
    opaque = alpha >= 16
    seeds = ~opaque
    seeds[0] = True
    seeds[-1] = True
    seeds[:, 0] = True
    seeds[:, -1] = True
    reach = ndimage.binary_propagation(seeds, mask=candidate | ~opaque)
    peeled = reach & candidate & opaque
    alpha[peeled] = 0
    return int(peeled.sum())


def drop_pale_islands(alpha, rgb):
    opaque = alpha >= 16
    labeled, count = ndimage.label(opaque)
    if count <= 1:
        return 0
    lum = rgb.mean(axis=2)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    areas = ndimage.sum(opaque, labeled, index=range(1, count + 1))
    main = int(np.argmax(areas)) + 1
    dropped = 0
    for index in range(1, count + 1):
        if index == main:
            continue
        component = labeled == index
        area = int(component.sum())
        pale_frac = float(((chroma <= 16) & (lum >= 190) & component).sum()) / max(area, 1)
        if pale_frac >= 0.65 and float(chroma[component].mean()) <= 16:
            alpha[component] = 0
            dropped += area
    return dropped


def drop_tiny_gray(alpha, rgb, max_area=120):
    opaque = alpha >= 16
    labeled, count = ndimage.label(opaque)
    if count <= 1:
        return 0
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    areas = ndimage.sum(opaque, labeled, index=range(1, count + 1))
    main = int(np.argmax(areas)) + 1
    dropped = 0
    for index in range(1, count + 1):
        if index == main:
            continue
        component = labeled == index
        area = int(component.sum())
        if area <= max_area and float(chroma[component].mean()) <= 18:
            alpha[component] = 0
            dropped += area
    return dropped


def strip_sticker_outline(im):
    """Снять запечённую белую обводку и серую кайму, оставив сам рисунок."""
    src = np.array(im.convert("RGBA"))
    arr = src.copy()
    rgb = arr[:, :, :3].astype(np.float32)
    alpha = arr[:, :, 3].astype(np.uint8)
    lum = rgb.mean(axis=2)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)

    opaque = alpha >= 16
    dist = ndimage.distance_transform_edt(opaque)
    shadow = opaque & (chroma <= 8) & (lum >= 90) & (dist <= 8)
    peel_from_edge(alpha, shadow)

    opaque = alpha >= 16
    std = opaque_std(lum, opaque, 5)
    white = opaque & (chroma <= 6) & (lum >= 242) & (std <= 5.5)
    peel_from_edge(alpha, white)

    opaque = alpha >= 16
    std = opaque_std(lum, opaque, 5)
    halo = opaque & (chroma <= 14) & (lum >= 185) & (std <= 8.2)
    peel_from_edge(alpha, halo)

    # Дальше снимаем только остатки уже срезанной каймы, чтобы не съесть снег.
    peeled = (src[:, :, 3] >= 16) & (alpha < 16)
    band = ndimage.binary_dilation(peeled, iterations=8)

    for _ in range(6):
        opaque = alpha >= 16
        edge = ndimage.binary_dilation(~opaque) & opaque
        white = edge & band & (chroma <= 10) & (lum >= 235)
        if not white.any():
            break
        alpha[white] = 0

    for _ in range(10):
        opaque = alpha >= 16
        std = opaque_std(lum, opaque, 3)
        edge = ndimage.binary_dilation(~opaque) & opaque
        gray = edge & band & (chroma <= 14) & (lum >= 70) & (lum < 230) & (std <= 16)
        if not gray.any():
            break
        alpha[gray] = 0

    peel_light_fringe(alpha, lum, chroma, band)
    drop_pale_islands(alpha, rgb)
    drop_tiny_gray(alpha, rgb)
    arr[:, :, 3] = alpha
    arr[alpha == 0, :3] = 0
    return Image.fromarray(arr, "RGBA")


def peel_light_fringe(alpha, lum, chroma, band, rounds=8):
    """Снять смешанную светлую кайму: край ярче рисунка на 3 px внутрь."""
    height, width = alpha.shape
    yy, xx = np.indices((height, width))
    for _ in range(rounds):
        opaque = alpha >= 16
        dist = ndimage.distance_transform_edt(opaque)
        edge = opaque & (dist <= 1.5)
        gy, gx = np.gradient(dist)
        mag = np.hypot(gx, gy) + 1e-6
        iy = np.clip(np.rint(yy + 3.0 * gy / mag).astype(int), 0, height - 1)
        ix = np.clip(np.rint(xx + 3.0 * gx / mag).astype(int), 0, width - 1)
        inward_lum = lum[iy, ix]
        inward_chr = chroma[iy, ix]
        # Снег и белый мех шапки сами светлые внутри, их не трогаем.
        pale_inward = (inward_lum >= 185) & (inward_chr <= 18)
        fringe = (
            edge
            & band
            & (lum >= 150)
            & (chroma <= 24)
            & ((lum - inward_lum) >= 18)
            & ~pale_inward
        )
        if not fringe.any():
            break
        alpha[fringe] = 0


def save_png(image, target):
    """Писать через временный файл: на Windows прямая перезапись иногда даёт Errno 22."""
    tmp = target.with_name(target.stem + ".tmp.png")
    image.save(tmp, "PNG", dpi=(300, 300))
    os.replace(tmp, target)


def load_font(size):
    font = ImageFont.truetype(str(FONT_PATH), size)
    font.set_variation_by_axes([700])
    return font


def fit_font(text, max_width, stroke):
    low, high = FONT_MIN, FONT_MAX
    best = load_font(low)
    while low <= high:
        size = (low + high) // 2
        font = load_font(size)
        bbox = font.getbbox(text, stroke_width=stroke)
        width = bbox[2] - bbox[0]
        if width <= max_width:
            best = font
            low = size + 1
        else:
            high = size - 1
    return best


def caption_max_width():
    return CANVAS - 2 * (PLATE_PAD + EDGE_SAFE)


def draw_caption(canvas, text):
    font = fit_font(text, caption_max_width(), STROKE)
    bbox = font.getbbox(text, stroke_width=STROKE)
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    x = (CANVAS - width) // 2 - bbox[0]
    y = CANVAS - CAPTION_BOTTOM - PLATE_PAD - EDGE_SAFE - height - bbox[1]
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (x, y),
        text,
        font=font,
        fill=(255, 252, 246, 255),
        stroke_width=HALO,
        stroke_fill=(255, 255, 255, 255),
    )
    draw.text(
        (x, y),
        text,
        font=font,
        fill=(255, 250, 242, 255),
        stroke_width=STROKE,
        stroke_fill=(24, 42, 34, 255),
    )
    return (x + bbox[0], y + bbox[1], x + bbox[2], y + bbox[3])


def draw_caption_lines(canvas, lines):
    size = min(fit_font(line, caption_max_width(), STROKE).size for line in lines)
    font = load_font(size)
    metrics = []
    for line in lines:
        bbox = font.getbbox(line, stroke_width=STROKE)
        metrics.append((line, bbox, bbox[2] - bbox[0], bbox[3] - bbox[1]))

    total_h = sum(item[3] for item in metrics) + WRAP_GAP * (len(metrics) - 1)
    y_cursor = CANVAS - WRAP_BOTTOM - PLATE_PAD - EDGE_SAFE - total_h
    draw = ImageDraw.Draw(canvas)
    boxes = []
    for line, bbox, width, height in metrics:
        x = (CANVAS - width) // 2 - bbox[0]
        y = y_cursor - bbox[1]
        draw.text(
            (x, y),
            line,
            font=font,
            fill=(255, 252, 246, 255),
            stroke_width=HALO,
            stroke_fill=(255, 255, 255, 255),
        )
        draw.text(
            (x, y),
            line,
            font=font,
            fill=(255, 250, 242, 255),
            stroke_width=STROKE,
            stroke_fill=(24, 42, 34, 255),
        )
        boxes.append((x + bbox[0], y + bbox[1], x + bbox[2], y + bbox[3]))
        y_cursor += height + WRAP_GAP
    caption_box = (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )
    return caption_box


def add_outline_and_shadow(subject):
    alpha = subject.getchannel("A")
    kernel = OUTLINE * 2 + 1
    dilated = Image.fromarray(
        ndimage.maximum_filter(np.array(alpha), size=kernel).astype(np.uint8),
        "L",
    )
    shadow_mask = dilated.filter(ImageFilter.GaussianBlur(SHADOW_BLUR))
    shadow_mask = shadow_mask.point(lambda value: int(value * 0.38))

    shadow = Image.new("RGBA", subject.size, (16, 28, 40, 255))
    shadow.putalpha(shadow_mask)
    shifted = Image.new("RGBA", subject.size, (0, 0, 0, 0))
    shifted.paste(shadow, (0, SHADOW_OFFSET), shadow)

    plate = Image.new("RGBA", subject.size, (255, 255, 255, 255))
    plate.putalpha(dilated)

    composed = Image.new("RGBA", subject.size, (0, 0, 0, 0))
    composed.alpha_composite(shifted)
    composed.alpha_composite(plate)
    composed.alpha_composite(subject)
    return composed


def disk(radius):
    axis = np.arange(-radius, radius + 1)
    yy, xx = np.meshgrid(axis, axis, indexing="ij")
    return (xx * xx + yy * yy) <= radius * radius


def largest_component(mask):
    labeled, count = ndimage.label(mask)
    if count <= 1:
        return mask
    sizes = ndimage.sum(mask, labeled, index=range(1, count + 1))
    keep = int(np.argmax(sizes)) + 1
    return labeled == keep


def rounded_mask(box, radius):
    left, top, right, bottom = [int(round(value)) for value in box]
    left = max(0, min(CANVAS - 2, left))
    top = max(0, min(CANVAS - 2, top))
    right = max(left + 1, min(CANVAS - 1, right))
    bottom = max(top + 1, min(CANVAS - 1, bottom))
    radius = max(4, min(int(radius), (right - left) // 2, (bottom - top) // 2))
    image = Image.new("L", (CANVAS, CANVAS), 0)
    ImageDraw.Draw(image).rounded_rectangle((left, top, right, bottom), radius=radius, fill=255)
    return np.array(image) >= 128


def caption_plate_mask(caption_box):
    """Гладкая плашка вокруг подписи: линия реза не должна обходить буквы."""
    left, top, right, bottom = caption_box
    left = max(EDGE_SAFE, int(left) - PLATE_PAD)
    top = max(EDGE_SAFE, int(top) - PLATE_PAD)
    right = min(CANVAS - EDGE_SAFE - 1, int(right) + PLATE_PAD)
    bottom = min(CANVAS - EDGE_SAFE - 1, int(bottom) + PLATE_PAD)
    radius = max(PLATE_RADIUS, (bottom - top) // 2)
    return rounded_mask((left, top, right, bottom), radius)


def connect_character_and_caption(char_plate, cap_plate):
    """Склеить картинку и плашку широкой перемычкой, чтобы наклейка снималась целиком."""
    merged = char_plate | cap_plate
    char_rows = np.flatnonzero(char_plate.any(axis=1))
    cap_rows = np.flatnonzero(cap_plate.any(axis=1))
    if char_rows.size == 0 or cap_rows.size == 0:
        return merged

    char_bottom = int(char_rows[-1])
    cap_top = int(cap_rows[0])

    # Где силуэты совпадают по горизонтали, закрыть вертикальный зазор.
    overlap_cols = char_plate.any(axis=0) & cap_plate.any(axis=0)
    for x in np.flatnonzero(overlap_cols):
        char_ys = np.flatnonzero(char_plate[:, x])
        cap_ys = np.flatnonzero(cap_plate[:, x])
        y0 = int(char_ys[-1])
        y1 = int(cap_ys[0])
        if y1 > y0:
            merged[y0 : y1 + 1, x] = True

    cap_xs = np.flatnonzero(cap_plate.any(axis=0))
    cap_left, cap_right = int(cap_xs[0]), int(cap_xs[-1])
    cap_w = cap_right - cap_left + 1
    bridge_w = max(BRIDGE_WIDTH, int(cap_w * BRIDGE_RATIO))
    cx = (cap_left + cap_right) // 2

    band_top = max(0, char_bottom - 56)
    char_xs = np.flatnonzero(char_plate[band_top : char_bottom + 1].any(axis=0))
    if char_xs.size:
        char_cx = int((int(char_xs[0]) + int(char_xs[-1])) / 2)
        cx = int(0.4 * char_cx + 0.6 * cx)

    left = cx - bridge_w // 2
    right = left + bridge_w - 1
    if left < cap_left:
        right += cap_left - left
        left = cap_left
    if right > cap_right:
        left -= right - cap_right
        right = cap_right
    left = max(EDGE_SAFE, left)
    right = min(CANVAS - EDGE_SAFE - 1, right)

    y0 = max(EDGE_SAFE, char_bottom - 36)
    y1 = min(CANVAS - EDGE_SAFE - 1, max(cap_top + 28, char_bottom + 8))
    if cap_top > char_bottom:
        waist = int(merged[char_bottom : cap_top + 1].sum(axis=1).min())
    else:
        waist = cap_w
    # Прямоугольную перемычку добавляем только если стык ещё узкий.
    if waist < bridge_w and y1 > y0 and right > left:
        neck_radius = min(32, max(10, (right - left) // 5), max(8, (y1 - y0) // 2))
        merged |= rounded_mask((left, y0, right, y1), neck_radius)

    merged = ndimage.binary_closing(merged, structure=disk(24))
    merged = ndimage.binary_fill_holes(merged)
    return largest_component(merged)


def unify_backing(sticker, character, caption_box):
    """Собрать персонажа и подпись в одну белую подложку с зазором вокруг текста."""
    arr = np.array(sticker)
    char_alpha = np.array(character.getchannel("A"))
    # Тень полупрозрачная, в подложку берём только плотный контур персонажа.
    char_mask = char_alpha >= 128
    char_plate = ndimage.binary_closing(char_mask, structure=disk(10))
    char_plate = ndimage.binary_fill_holes(char_plate)
    # Сердечки и мелкий реквизит должны остаться на той же наклейке.
    char_plate = ndimage.binary_closing(char_plate, structure=disk(28))
    char_plate = ndimage.binary_fill_holes(char_plate)
    # Белое поле вокруг персонажа, чтобы рез не подходил к рисунку ближе 3 мм.
    char_plate = ndimage.binary_dilation(char_plate, structure=disk(PLATE_PAD))
    char_plate = ndimage.binary_fill_holes(char_plate)

    cap_plate = caption_plate_mask(caption_box)
    solid = connect_character_and_caption(char_plate, cap_plate)
    solid = ndimage.binary_fill_holes(solid)
    solid = largest_component(solid)
    solid[:EDGE_SAFE, :] = False
    solid[-EDGE_SAFE:, :] = False
    solid[:, :EDGE_SAFE] = False
    solid[:, -EDGE_SAFE:] = False
    solid = ndimage.binary_fill_holes(solid)
    solid = largest_component(solid)

    # Сгладить край подложки, чтобы нож плоттера не шёл по рваному контуру.
    soft = ndimage.gaussian_filter(solid.astype(np.float32), sigma=3.0)
    plate_alpha = np.clip((soft - 0.42) / 0.16, 0, 1)
    plate_alpha = (plate_alpha * 255).astype(np.uint8)

    plate = np.zeros_like(arr)
    plate[:, :, 0] = 255
    plate[:, :, 1] = 255
    plate[:, :, 2] = 255
    plate[:, :, 3] = plate_alpha

    base = Image.fromarray(plate, "RGBA")
    # Исходный стикер кладём поверх: персонаж и буквы остаются, дырки букв закрывает белое.
    base.alpha_composite(sticker)

    # Тень и полупрозрачный край не должны торчать за линию реза.
    out = np.array(base)
    out[:, :, 3] = np.minimum(out[:, :, 3], plate_alpha)
    edge = (plate_alpha > 0) & (plate_alpha < 255)
    out[edge, 3] = plate_alpha[edge]
    return ensure_safe_pad(clean_plate(Image.fromarray(out, "RGBA")))


def artwork_mask(arr):
    rgb = arr[:, :, :3].astype(np.int16)
    alpha = arr[:, :, 3] >= 128
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    lum = rgb.mean(axis=2)
    return alpha & ((chroma >= 32) | (lum <= 110))


def ensure_safe_pad(sticker, min_px=SAFE_PAD_PX):
    """Расширить белую подложку, пока рисунок и текст не отойдут от реза на 3 мм."""
    arr = np.array(sticker)
    alpha = arr[:, :, 3] >= 128
    artwork = artwork_mask(arr)
    if not artwork.any() or not alpha.any():
        return sticker
    dist = ndimage.distance_transform_edt(alpha)
    current = float(dist[artwork].min())
    need = int(math.ceil(min_px - current))
    if need <= 0:
        return sticker
    # Запас на сглаживание края, иначе гаусс снова съест миллиметры.
    plate = ndimage.binary_dilation(alpha, structure=disk(need + 10))
    plate[:EDGE_SAFE, :] = False
    plate[-EDGE_SAFE:, :] = False
    plate[:, :EDGE_SAFE] = False
    plate[:, -EDGE_SAFE:] = False
    plate = ndimage.binary_fill_holes(plate)
    plate = largest_component(plate)
    soft = ndimage.gaussian_filter(plate.astype(np.float32), sigma=2.0)
    plate_alpha = np.clip((soft - 0.42) / 0.16, 0, 1)
    plate_alpha = (plate_alpha * 255).astype(np.uint8)
    out = arr.copy()
    grow = (plate_alpha > 0) & (arr[:, :, 3] < 128)
    out[grow, 0] = 255
    out[grow, 1] = 255
    out[grow, 2] = 255
    out[grow, 3] = plate_alpha[grow]
    inside = plate_alpha >= 128
    out[~inside & (arr[:, :, 3] < 128), 3] = 0
    return clean_plate(Image.fromarray(out, "RGBA"))


def clean_plate(sticker):
    """Убрать серую кайму: прозрачный край и белая плашка должны быть чисто белыми."""
    arr = np.array(sticker.convert("RGBA"))
    alpha = arr[:, :, 3].astype(np.float32) / 255.0
    rgb = arr[:, :, :3].astype(np.float32)
    rgb = rgb * alpha[:, :, None] + 255.0 * (1.0 - alpha[:, :, None])
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    near_white = (rgb.min(axis=2) >= 240) & (chroma <= 18)
    rgb[near_white] = 255
    arr[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    arr[arr[:, :, 3] == 0, :3] = 255
    return Image.fromarray(arr, "RGBA")


def place_character(source, text_band, source_name=None):
    cut = trim(remove_background(source), pad=TRIM_PAD)
    if source_name in OUTLINE_TARGETS:
        cut = trim(strip_sticker_outline(cut), pad=TRIM_PAD)
    # Оставляем место под белый зазор и край холста.
    inset = PLATE_PAD + EDGE_SAFE + 16
    max_w = CANVAS - MARGIN * 2 - inset
    max_h = CANVAS - MARGIN - text_band - inset
    scale = min(max_w / cut.width, max_h / cut.height)
    resized = cut.resize(
        (max(1, int(cut.width * scale)), max(1, int(cut.height * scale))),
        Image.Resampling.LANCZOS,
    )
    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    x = (CANVAS - resized.width) // 2
    y = MARGIN + inset // 2 + (max_h - resized.height) // 2
    canvas.alpha_composite(resized, (x, y))
    # На печати персонаж лежит прямо на белой плашке, без второй обводки и тени.
    return canvas


def compose(source, caption, source_name=None):
    canvas = place_character(source, TEXT_BAND + PLATE_PAD + 12, source_name)
    character = canvas.copy()
    caption_box = draw_caption(canvas, caption)
    return unify_backing(canvas, character, caption_box)


def compose_wrapped(source, lines, source_name=None):
    size = min(fit_font(line, caption_max_width(), STROKE).size for line in lines)
    font = load_font(size)
    line_heights = [
        font.getbbox(line, stroke_width=STROKE)[3] - font.getbbox(line, stroke_width=STROKE)[1]
        for line in lines
    ]
    text_band = sum(line_heights) + WRAP_GAP * (len(lines) - 1) + WRAP_EXTRA + PLATE_PAD
    canvas = place_character(source, text_band, source_name)
    character = canvas.copy()
    caption_box = draw_caption_lines(canvas, lines)
    return unify_backing(canvas, character, caption_box)


def jobs():
    for name, caption in OLD_STICKERS:
        yield RAW_OLD / name, name, caption, None
    for name, caption in NEW_STICKERS:
        yield RAW_NEW / name, name, caption, WRAPS.get(name)


def main():
    if not FONT_PATH.exists():
        raise SystemExit(f"Нет шрифта: {FONT_PATH}")
    OUT.mkdir(exist_ok=True)
    for source_path, name, caption, lines in jobs():
        if not source_path.exists():
            raise SystemExit(f"Нет исходника: {source_path}")
        source = Image.open(source_path)
        if source.size != (1024, 1024):
            raise SystemExit(f"{source_path.name}: размер {source.size}, нужен 1024x1024")
        sticker = compose_wrapped(source, lines, name) if lines else compose(source, caption, name)
        if sticker.size != (CANVAS, CANVAS):
            raise SystemExit(f"{name}: размер {sticker.size}, нужен {CANVAS}x{CANVAS}")
        target = OUT / name
        save_png(sticker, target)
        print(f"{name}: {target.stat().st_size / 1024:.0f} КБ — {caption}")


if __name__ == "__main__":
    main()
