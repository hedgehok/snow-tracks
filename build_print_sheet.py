"""Сверстать печатные листы и контуры плоттерной резки из stickers_print_hd/."""

from __future__ import annotations

import json
import math
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw
from scipy import ndimage
from scipy.signal import fftconvolve

ROOT = Path(__file__).resolve().parent
HD = ROOT / "stickers_print_hd"
OUT = ROOT / "print_stickers"
ICC_PATH = ROOT / "profiles" / "ISOcoated_v2_300_eci.icc"

DPI = 300
MM_PER_INCH = 25.4
PX_PER_MM = DPI / MM_PER_INCH
PT_PER_MM = 72 / MM_PER_INCH
MARGIN_MM = 10.0
GAP_MM = 10.0
BLEED_MM = 3.0
MARK_KEEPOUT_MM = 12.0
MAX_TAC = 270.0
STICKER_PX = 1024
SIZES_CM = (5,)
DEFAULT_SIZE_CM = 5
PACK_PX_PER_MM = 3.0
PACK_SEED = 20261224
ROTATIONS = (-16.0, -11.0, -6.0, 0.0, 6.0, 11.0, 16.0)

FORMATS = {
    "A5": {"width_mm": 148.0, "height_mm": 210.0, "width_px": 1748, "height_px": 2480},
}
A5_SAFE_X_MM = 10.0
A5_SAFE_Y_MM = 8.0
A5_ROW_GAP_MM = 3.2
A5_ANGLES = (0.0,)

CUT_RGB = (255, 0, 255)
CUT_STROKE_PT = 0.216
CUT_STROKE_MM = CUT_STROKE_PT / PT_PER_MM
_CMYK_TRANSFORM = None


def mm_to_px(mm):
    return mm * PX_PER_MM


def disk(radius):
    axis = np.arange(-radius, radius + 1)
    yy, xx = np.meshgrid(axis, axis, indexing="ij")
    return (xx * xx + yy * yy) <= radius * radius


def cmyk_transform():
    global _CMYK_TRANSFORM
    if _CMYK_TRANSFORM is None:
        if not ICC_PATH.exists():
            raise SystemExit(f"Нет профиля FOGRA39: {ICC_PATH}")
        srgb = ImageCms.createProfile("sRGB")
        fogra = ImageCms.getOpenProfile(str(ICC_PATH))
        _CMYK_TRANSFORM = ImageCms.buildTransformFromOpenProfiles(
            srgb,
            fogra,
            "RGB",
            "CMYK",
            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
        )
    return _CMYK_TRANSFORM


def limit_tac(cmyk, max_tac=MAX_TAC):
    arr = np.array(cmyk, dtype=np.float32)
    limit = max_tac * 255.0 / 100.0
    total = arr.sum(axis=2)
    over = total > limit
    if np.any(over):
        cmy_sum = arr[:, :, :3].sum(axis=2)
        allowed = np.maximum(limit - arr[:, :, 3], 0.0)
        scale = np.ones_like(total)
        need = over & (cmy_sum > 0)
        scale[need] = np.minimum(1.0, allowed[need] / cmy_sum[need])
        arr[:, :, 0] *= scale
        arr[:, :, 1] *= scale
        arr[:, :, 2] *= scale
        still = arr.sum(axis=2) > limit
        if np.any(still):
            arr[still, 3] = np.maximum(0.0, limit - arr[still, :3].sum(axis=1))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "CMYK")


def to_print_cmyk(image):
    rgb = image.convert("RGB")
    converted = ImageCms.applyTransform(rgb, cmyk_transform())
    return limit_tac(converted)


def list_stickers():
    files = sorted(HD.glob("*.png"))
    if not files:
        raise SystemExit(f"Нет HD-стикеров в {HD}. Сначала запустите build_stickers_hd.py")
    return files


def pack_scale():
    return PACK_PX_PER_MM


def mm_to_pack(mm):
    return mm * PACK_PX_PER_MM


def pack_to_mm(value):
    return value / PACK_PX_PER_MM


def moore_contour(mask):
    """Внешний контур по алгоритму Мура, обход по часовой стрелке."""
    height, width = mask.shape
    start = None
    for y in range(height):
        xs = np.flatnonzero(mask[y])
        if xs.size:
            start = (int(xs[0]), y)
            break
    if start is None:
        return []

    # 8 соседей по часовой стрелке, начиная с востока.
    dirs = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))

    def inside(x, y):
        return 0 <= x < width and 0 <= y < height and mask[y, x]

    contour = [start]
    # Стартуем так, будто пришли слева: внешний обход идёт по часовой стрелке.
    move_dir = 0
    current = start
    first_move = None
    guard = height * width * 4
    for _ in range(guard):
        # Ищем следующего соседа по часовой, начиная сразу после пикселя, откуда пришли.
        came_from = (move_dir + 4) % 8
        start_dir = (came_from + 1) % 8
        found = None
        for step in range(8):
            direction = (start_dir + step) % 8
            nx = current[0] + dirs[direction][0]
            ny = current[1] + dirs[direction][1]
            if inside(nx, ny):
                found = (nx, ny, direction)
                break
        if found is None:
            break
        current = (found[0], found[1])
        move_dir = found[2]
        if first_move is None:
            first_move = move_dir
        elif current == start and move_dir == first_move:
            break
        if current != start:
            contour.append(current)
        elif len(contour) > 2:
            break
    if contour[0] != contour[-1]:
        contour.append(contour[0])
    return contour


def rdp(points, epsilon):
    if len(points) < 3:
        return points
    start = np.array(points[0], dtype=np.float64)
    end = np.array(points[-1], dtype=np.float64)
    line = end - start
    length = np.hypot(line[0], line[1])
    max_dist = -1.0
    index = 0
    for i in range(1, len(points) - 1):
        point = np.array(points[i], dtype=np.float64)
        if length == 0:
            dist = np.hypot(*(point - start))
        else:
            dist = abs(line[0] * (start[1] - point[1]) - (start[0] - point[0]) * line[1]) / length
        if dist > max_dist:
            max_dist = dist
            index = i
    if max_dist > epsilon:
        left = rdp(points[: index + 1], epsilon)
        right = rdp(points[index:], epsilon)
        return left[:-1] + right
    return [points[0], points[-1]]


def chaikin(points, iterations=3):
    if len(points) < 3:
        return points
    ring = points[:-1] if points[0] == points[-1] else list(points)
    for _ in range(iterations):
        nxt = []
        count = len(ring)
        for i in range(count):
            p = ring[i]
            q = ring[(i + 1) % count]
            nxt.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            nxt.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        ring = nxt
    ring.append(ring[0])
    return ring


def smooth_contour(points, epsilon):
    if len(points) < 8:
        return points
    closed = list(points)
    if closed[0] != closed[-1]:
        closed.append(closed[0])
    simplified = rdp(closed, epsilon)
    if len(simplified) < 4:
        simplified = closed
    return chaikin(simplified, iterations=3)


def sticker_contour(sticker):
    alpha = np.array(sticker.getchannel("A"))
    mask = alpha >= 128
    mask = ndimage.binary_fill_holes(mask)
    raw = moore_contour(mask)
    # На холсте 1024 px допуск ~1.6 px, после уменьшения на лист контур останется гладким.
    return smooth_contour(raw, epsilon=1.6)


def transform_contour(contour, x_mm, y_mm, sticker_mm, source_px):
    scale = sticker_mm / source_px
    return [(x_mm + x * scale, y_mm + y * scale) for x, y in contour]


def rotate_point(x, y, cx, cy, angle_deg):
    # Pillow rotate() крутит против часовой стрелки в экранных координатах с осью Y вниз.
    rad = math.radians(angle_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    dx = x - cx
    dy = y - cy
    return cx + dx * cos_a + dy * sin_a, cy - dx * sin_a + dy * cos_a


def transform_contour_placed(contour, paste_x_mm, paste_y_mm, sticker_mm, source_px, angle_deg, rotated_size):
    scale = sticker_mm / source_px
    base_px = sticker_mm * PX_PER_MM
    cx = base_px / 2
    cy = base_px / 2
    offset_x = (rotated_size[0] - base_px) / 2
    offset_y = (rotated_size[1] - base_px) / 2
    placed = []
    for x, y in contour:
        rx, ry = rotate_point(x * scale * PX_PER_MM, y * scale * PX_PER_MM, cx, cy, angle_deg)
        placed.append(
            (
                paste_x_mm + (rx + offset_x) / PX_PER_MM,
                paste_y_mm + (ry + offset_y) / PX_PER_MM,
            )
        )
    return placed


def registration_marks(fmt):
    page = FORMATS[fmt]
    inset = 4.2
    arm = 2.6
    marks = []
    corners = (
        (inset, inset),
        (page["width_mm"] - inset, inset),
        (inset, page["height_mm"] - inset),
        (page["width_mm"] - inset, page["height_mm"] - inset),
    )
    for x, y in corners:
        marks.append(((x - arm, y), (x + arm, y)))
        marks.append(((x, y - arm), (x, y + arm)))
    return marks


def new_sheet(fmt):
    page = FORMATS[fmt]
    return Image.new("RGB", (page["width_px"], page["height_px"]), (255, 255, 255))


def whiten_transparent(sticker):
    arr = np.array(sticker.convert("RGBA"))
    arr[arr[:, :, 3] == 0, :3] = 255
    return Image.fromarray(arr, "RGBA")


def flatten_on_white(sticker):
    arr = np.array(sticker.convert("RGBA")).astype(np.float32)
    alpha = arr[:, :, 3:4] / 255.0
    rgb = arr[:, :, :3] * alpha + 255.0 * (1.0 - alpha)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    near_white = (rgb.min(axis=2) >= 240) & (chroma <= 18)
    rgb[near_white] = 255
    out = np.zeros_like(arr)
    out[:, :, :3] = rgb
    out[:, :, 3] = arr[:, :, 3]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def prepare_print_image(sticker, sticker_mm, angle_deg):
    size_px = max(1, int(round(mm_to_px(sticker_mm))))
    prepared = whiten_transparent(sticker)
    resized = prepared.resize((size_px, size_px), Image.Resampling.LANCZOS)
    if abs(angle_deg) >= 0.01:
        resized = resized.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    return flatten_on_white(resized)


def add_bleed(printed, bleed_mm=BLEED_MM):
    pad = max(1, int(math.ceil(mm_to_px(bleed_mm))))
    printed = flatten_on_white(printed)
    canvas = Image.new("RGBA", (printed.width + 2 * pad, printed.height + 2 * pad), (255, 255, 255, 0))
    canvas.paste(printed, (pad, pad), printed)
    arr = np.array(canvas)
    mask = arr[:, :, 3] >= 32
    dilated = ndimage.binary_dilation(mask, structure=disk(pad))
    white = np.full_like(arr, 255)
    white[:, :, 3] = np.where(dilated, 255, 0).astype(np.uint8)
    base = Image.fromarray(white, "RGBA")
    base.alpha_composite(canvas)
    bled = np.array(base)
    rgb = bled[:, :, :3].astype(np.int16)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    near_white = dilated & (rgb.min(axis=2) >= 240) & (chroma <= 18)
    bled[near_white, :3] = 255
    bled[dilated, 3] = 255
    bled[~dilated] = (255, 255, 255, 0)
    return Image.fromarray(bled, "RGBA"), pad


def paste_sticker(sheet, printed, x_mm, y_mm):
    bled, pad = add_bleed(printed)
    x = int(round(mm_to_px(x_mm))) - pad
    y = int(round(mm_to_px(y_mm))) - pad
    sheet.paste(bled, (x, y), bled)
    return printed.size


def draw_print_marks(sheet, fmt):
    draw = ImageDraw.Draw(sheet)
    for (x1, y1), (x2, y2) in registration_marks(fmt):
        draw.line(
            (mm_to_px(x1), mm_to_px(y1), mm_to_px(x2), mm_to_px(y2)),
            fill=(30, 30, 30),
            width=2,
        )


def empty_occupancy(fmt):
    page = FORMATS[fmt]
    width = int(round(mm_to_pack(page["width_mm"])))
    height = int(round(mm_to_pack(page["height_mm"])))
    return np.zeros((height, width), dtype=bool)


def make_occupancy(fmt):
    occ = empty_occupancy(fmt)
    margin = max(1, int(round(mm_to_pack(MARGIN_MM))))
    occ[:margin, :] = True
    occ[-margin:, :] = True
    occ[:, :margin] = True
    occ[:, -margin:] = True
    keep = max(margin, int(round(mm_to_pack(MARK_KEEPOUT_MM))))
    occ[:keep, :keep] = True
    occ[:keep, -keep:] = True
    occ[-keep:, :keep] = True
    occ[-keep:, -keep:] = True
    return occ


def blocked_for_gap(fmt, sticker_occ):
    # Поля и метки уже закрыты; 10 мм нужны между контурами резки, а не поверх поля.
    return make_occupancy(fmt) | dilate_occupied(sticker_occ, GAP_MM)


def sticker_pack_mask(sticker, sticker_mm, angle_deg):
    pack_px = max(1, int(round(mm_to_pack(sticker_mm))))
    small = sticker.resize((pack_px, pack_px), Image.Resampling.BILINEAR)
    if abs(angle_deg) >= 0.01:
        small = small.rotate(angle_deg, resample=Image.Resampling.BILINEAR, expand=True)
    alpha = np.array(small.getchannel("A"))
    mask = alpha >= 96
    # Небольшой запас, чтобы округление раскладки не съело зазор резки.
    mask = ndimage.binary_dilation(mask, iterations=1)
    return mask


def collision_map(occupied, mask):
    hits = fftconvolve(
        occupied.astype(np.float32),
        mask[::-1, ::-1].astype(np.float32),
        mode="valid",
    )
    return hits > 0.5


def best_position(occupied, mask):
    height, width = mask.shape
    if height > occupied.shape[0] or width > occupied.shape[1]:
        return None
    blocked = collision_map(occupied, mask)
    free = np.argwhere(~blocked)
    if free.size == 0:
        return None
    # Плотная укладка сверху вниз, слева направо.
    order = np.lexsort((free[:, 1], free[:, 0]))
    y, x = free[order[0]]
    return int(x), int(y)


def dilate_occupied(occupied, gap_mm):
    radius = max(1, int(round(mm_to_pack(gap_mm))))
    return ndimage.binary_dilation(occupied, structure=disk(radius))


def choose_placement(occupied, variants, preferred_angle):
    blocked = occupied
    candidates = []
    for angle, mask in variants:
        position = best_position(blocked, mask)
        if position is None:
            continue
        x, y = position
        candidates.append((y, x, angle, mask))
    if not candidates:
        return None
    best_y = min(item[0] for item in candidates)
    near = [item for item in candidates if item[0] <= best_y + mm_to_pack(5.0)]
    preferred = [item for item in near if abs(item[2] - preferred_angle) < 0.01]
    pool = preferred or near
    pool.sort(key=lambda item: (item[0], item[1], abs(item[2])))
    y, x, angle, mask = pool[0]
    return x, y, angle, mask


def content_bounds_mm(mask, x_mm, y_mm):
    rows, cols = np.nonzero(mask)
    return {
        "content_left": x_mm + pack_to_mm(int(cols.min())),
        "content_top": y_mm + pack_to_mm(int(rows.min())),
        "content_right": x_mm + pack_to_mm(int(cols.max()) + 1),
        "content_bottom": y_mm + pack_to_mm(int(rows.max()) + 1),
    }


def clamp_shift(desired, min_shift, max_shift):
    if min_shift <= max_shift:
        return min(max(desired, min_shift), max_shift)
    # Кластер уже шире безопасной зоны: оставляем упакованные координаты.
    return 0.0


def center_placements(placements, fmt):
    if not placements:
        return placements
    page = FORMATS[fmt]
    min_x = min(item["content_left"] for item in placements)
    min_y = min(item["content_top"] for item in placements)
    max_x = max(item["content_right"] for item in placements)
    max_y = max(item["content_bottom"] for item in placements)
    shift_x = (page["width_mm"] - (max_x - min_x)) / 2 - min_x
    shift_y = (page["height_mm"] - (max_y - min_y)) / 2 - min_y
    # Выравниваем по силуэтам наклеек и не выпускаем рез к краю листа.
    shift_x = clamp_shift(
        shift_x,
        MARK_KEEPOUT_MM - min_x,
        page["width_mm"] - MARK_KEEPOUT_MM - max_x,
    )
    shift_y = clamp_shift(
        shift_y,
        MARK_KEEPOUT_MM - min_y,
        page["height_mm"] - MARK_KEEPOUT_MM - max_y,
    )
    for item in placements:
        item["x_mm"] += shift_x
        item["y_mm"] += shift_y
        item["content_left"] += shift_x
        item["content_right"] += shift_x
        item["content_top"] += shift_y
        item["content_bottom"] += shift_y
    return placements


def sticker_metrics(sticker, sticker_mm, angle_deg):
    mask = sticker_pack_mask(sticker, sticker_mm, angle_deg)
    rows, cols = np.nonzero(mask)
    return {
        "mask": mask,
        "width_mm": pack_to_mm(int(cols.max() - cols.min() + 1)),
        "height_mm": pack_to_mm(int(rows.max() - rows.min() + 1)),
        "left_pad_mm": pack_to_mm(int(cols.min())),
        "top_pad_mm": pack_to_mm(int(rows.min())),
    }


def row_fits(widths, usable_w):
    if not widths:
        return True
    return sum(widths) + A5_ROW_GAP_MM * (len(widths) - 1) <= usable_w + 0.2


def plan_a5_rows(chunk):
    remaining = list(chunk)
    rows = []
    need_triple = len(chunk) > 8 or len(chunk) % 2 == 1
    usable_w = FORMATS["A5"]["width_mm"] - 2 * A5_SAFE_X_MM
    if need_triple:
        best = None
        for i in range(len(remaining)):
            for j in range(i + 1, len(remaining)):
                for k in range(j + 1, len(remaining)):
                    trio = [remaining[i], remaining[j], remaining[k]]
                    if row_fits([item["width_mm"] for item in trio], usable_w):
                        score = sum(item["width_mm"] for item in trio)
                        if best is None or score < best[0]:
                            best = (score, i, j, k)
        if best is None:
            if len(chunk) > 8:
                return None
        else:
            _, i, j, k = best
            rows.append([remaining[i], remaining[j], remaining[k]])
            for index in sorted((i, j, k), reverse=True):
                remaining.pop(index)
    while remaining:
        rows.append(remaining[:2] if len(remaining) >= 2 else remaining[:1])
        remaining = remaining[2:] if len(remaining) >= 2 else []
    if len(rows) > 4:
        return None
    usable_h = FORMATS["A5"]["height_mm"] - 2 * A5_SAFE_Y_MM
    total_h = sum(max(item["height_mm"] for item in row) for row in rows)
    if total_h > usable_h:
        return None
    return rows


def choose_a5_sheet(pool):
    take = min(9, len(pool))
    while take >= 1:
        candidate = pool[:take]
        rows = plan_a5_rows(candidate)
        if rows is None and take >= 3:
            for extra in range(take, min(len(pool), take + 8)):
                trial = pool[: take - 1] + [pool[extra]]
                rows = plan_a5_rows(trial)
                if rows is not None:
                    candidate = trial
                    break
        if rows is not None:
            return candidate, rows
        take -= 1
    raise SystemExit("A5: не удалось собрать лист")


def place_a5_rows(rows, sticker_mm):
    page = FORMATS["A5"]
    usable_w = page["width_mm"] - 2 * A5_SAFE_X_MM
    usable_h = page["height_mm"] - 2 * A5_SAFE_Y_MM
    prepared_rows = []
    angle_index = 0
    for row in rows:
        prepared = []
        for item in row:
            angle = A5_ANGLES[angle_index % len(A5_ANGLES)]
            angle_index += 1
            metrics = sticker_metrics(item["sticker"], sticker_mm, angle)
            prepared.append({**item, "angle": angle, **metrics})
        needed = sum(item["width_mm"] for item in prepared) + GAP_MM * max(0, len(prepared) - 1)
        if needed > usable_w + 0.05:
            prepared = []
            for item in row:
                metrics = sticker_metrics(item["sticker"], sticker_mm, 0.0)
                prepared.append({**item, "angle": 0.0, **metrics})
        prepared_rows.append(prepared)

    row_heights = [max(item["height_mm"] for item in row) for row in prepared_rows]
    if sum(row_heights) > usable_h:
        prepared_rows = []
        for row in rows:
            prepared = []
            for item in row:
                metrics = sticker_metrics(item["sticker"], sticker_mm, 0.0)
                prepared.append({**item, "angle": 0.0, **metrics})
            prepared_rows.append(prepared)
        row_heights = [max(item["height_mm"] for item in row) for row in prepared_rows]
    block_h = sum(row_heights) + GAP_MM * max(0, len(prepared_rows) - 1)
    y = max(A5_SAFE_Y_MM, (page["height_mm"] - block_h) / 2)
    placements = []
    for row, row_h in zip(prepared_rows, row_heights):
        widths = [item["width_mm"] for item in row]
        inner_gaps = max(0, len(row) - 1)
        if len(row) == 2:
            gap_x = usable_w - sum(widths)
            side = 0.0
        else:
            needed = sum(widths) + GAP_MM * inner_gaps
            if needed > usable_w + 0.05:
                raise SystemExit("A5: ряд наклеек не помещается по ширине")
            extra = usable_w - needed
            side = extra / 2
            gap_x = GAP_MM if len(row) > 1 else 0.0
        if len(row) == 2 and gap_x < GAP_MM:
            raise SystemExit("A5: ряд наклеек не помещается по ширине")
        x = A5_SAFE_X_MM + side
        for item in row:
            content_top = y + (row_h - item["height_mm"]) / 2
            placements.append(
                {
                    "path": item["path"],
                    "sticker": item["sticker"],
                    "angle": item["angle"],
                    "x_mm": x - item["left_pad_mm"],
                    "y_mm": content_top - item["top_pad_mm"],
                }
            )
            x += item["width_mm"] + gap_x
        y += row_h + GAP_MM
    return placements


# Лист 2 пользователь оставил как образец: те же наклейки и посадка.
LOCKED_SHEET_2 = (
    ("16-nodog.png", 8.667, 4.667, -6.0),
    ("13_vecherinka.png", 52.333, 4.667, 6.0),
    ("13-beaver.png", 88.0, 27.333, -6.0),
    ("12-chicken.png", 4.667, 52.667, 6.0),
    ("09_teplo.png", 48.333, 67.333, -16.0),
    ("08-boots.png", 88.667, 79.333, -11.0),
    ("10_klass.png", 19.0, 100.667, -6.0),
    ("16_ukral_rozhdestvo.png", 51.0, 120.667, -6.0),
    ("12_oy_ne_mogu.png", 0.0, 137.0, 11.0),
    ("17_izuchayu_ptits.png", 88.333, 144.0, -11.0),
)
_IMAGE_CACHE = {}
_MASK_CACHE = {}


def sticker_image(path):
    cached = _IMAGE_CACHE.get(path)
    if cached is None:
        cached = Image.open(path).convert("RGBA")
        _IMAGE_CACHE[path] = cached
    return cached


def cached_pack_mask(path, sticker_mm, angle_deg):
    key = (path.name, float(sticker_mm), float(angle_deg))
    cached = _MASK_CACHE.get(key)
    if cached is None:
        cached = sticker_pack_mask(sticker_image(path), sticker_mm, float(angle_deg))
        _MASK_CACHE[key] = cached
    return cached


def occupy_mask(occupied, mask, x, y):
    y0 = max(0, y)
    x0 = max(0, x)
    y1 = min(occupied.shape[0], y + mask.shape[0])
    x1 = min(occupied.shape[1], x + mask.shape[1])
    if y0 >= y1 or x0 >= x1:
        return
    occupied[y0:y1, x0:x1] |= mask[y0 - y : y1 - y, x0 - x : x1 - x]


def make_placement(path, sticker, angle, mask, x, y):
    x_mm = pack_to_mm(x)
    y_mm = pack_to_mm(y)
    return {
        "path": path,
        "sticker": sticker,
        "angle": float(angle),
        "x_mm": x_mm,
        "y_mm": y_mm,
        "width_mm": pack_to_mm(mask.shape[1]),
        "height_mm": pack_to_mm(mask.shape[0]),
        "mask": mask,
        **content_bounds_mm(mask, x_mm, y_mm),
    }


def best_scatter_position(blocked, mask, rng):
    height, width = mask.shape
    if height > blocked.shape[0] or width > blocked.shape[1]:
        return None
    free = np.argwhere(~collision_map(blocked, mask))
    if free.size == 0:
        return None
    bottoms = free[:, 0] + height
    rights = free[:, 1] + width
    noise = rng.random(len(free)) * 2.0
    order = np.lexsort((noise, rights, bottoms))
    y, x = free[order[0]]
    return int(x), int(y)


def place_path(path, sticker_occ, fmt, size_cm, rng, scatter=True):
    sticker_mm = size_cm * 10.0
    sticker = sticker_image(path)
    preferred = float(rng.choice(ROTATIONS))
    blocked = blocked_for_gap(fmt, sticker_occ)
    candidates = []
    for angle in ROTATIONS:
        mask = cached_pack_mask(path, sticker_mm, float(angle))
        if scatter:
            position = best_scatter_position(blocked, mask, rng)
        else:
            position = best_position(blocked, mask)
        if position is None:
            continue
        x, y = position
        candidates.append((y + mask.shape[0], x, float(angle), mask))
    if not candidates:
        return None
    best_bottom = min(item[0] for item in candidates)
    near = [item for item in candidates if item[0] <= best_bottom + mm_to_pack(4.0)]
    preferred_pool = [item for item in near if abs(item[2] - preferred) < 0.01]
    chosen = preferred_pool or near
    chosen.sort(key=lambda item: (item[0], item[1], abs(item[2])))
    bottom, x, angle, mask = chosen[0]
    y = int(bottom - mask.shape[0])
    occupy_mask(sticker_occ, mask, x, y)
    return make_placement(path, sticker, angle, mask, x, y)


def pack_sheet_paths(fmt, size_cm, paths, seed, scatter=True):
    rng = np.random.default_rng(seed)
    sticker_mm = size_cm * 10.0
    sticker_occ = empty_occupancy(fmt)
    placements = []
    leftover = []
    order = list(paths)
    rng.shuffle(order)
    order.sort(key=lambda path: int(cached_pack_mask(path, sticker_mm, 0.0).sum()), reverse=True)
    for path in order:
        placed = place_path(path, sticker_occ, fmt, size_cm, rng, scatter=scatter)
        if placed is None:
            leftover.append(path)
            continue
        placements.append(placed)
    pending = leftover
    leftover = []
    for path in pending:
        placed = place_path(path, sticker_occ, fmt, size_cm, rng, scatter=scatter)
        if placed is None:
            leftover.append(path)
            continue
        placements.append(placed)
    return placements, leftover


def pack_scatter_sheet(fmt, size_cm, paths, seed):
    return pack_sheet_paths(fmt, size_cm, paths, seed, scatter=True)


def pack_dense_sheet(fmt, size_cm, paths, seed):
    return pack_sheet_paths(fmt, size_cm, paths, seed, scatter=False)


def slot_fits(fmt, sticker_occ, mask, x, y):
    blocked = blocked_for_gap(fmt, sticker_occ)
    if x < 0 or y < 0:
        return False
    if y + mask.shape[0] > blocked.shape[0] or x + mask.shape[1] > blocked.shape[1]:
        return False
    return not bool(collision_map(blocked, mask)[y, x])


def pack_grid_sheet(fmt, size_cm, paths, seed, cols=2):
    rng = np.random.default_rng(seed)
    sticker_mm = size_cm * 10.0
    page = FORMATS[fmt]
    page_w = int(round(mm_to_pack(page["width_mm"])))
    page_h = int(round(mm_to_pack(page["height_mm"])))
    keep = max(1, int(round(mm_to_pack(MARK_KEEPOUT_MM))))
    gap = max(1, int(round(mm_to_pack(GAP_MM))))
    usable_w = page_w - 2 * keep
    col_w = usable_w / cols
    sticker_occ = empty_occupancy(fmt)
    placements = []
    leftover = []
    order = list(paths)
    rng.shuffle(order)
    order.sort(key=lambda path: int(cached_pack_mask(path, sticker_mm, 0.0).sum()), reverse=True)
    skyline = [keep for _ in range(cols)]
    for path in order:
        sticker = sticker_image(path)
        mask = cached_pack_mask(path, sticker_mm, 0.0)
        blocked = blocked_for_gap(fmt, sticker_occ)
        hits = collision_map(blocked, mask)
        best = None
        for col in range(cols):
            x = int(round(keep + col * col_w + (col_w - mask.shape[1]) / 2))
            x = min(max(keep, x), page_w - keep - mask.shape[1])
            y = skyline[col]
            limit = min(page_h - keep - mask.shape[0], hits.shape[0] - 1)
            if x < 0 or x >= hits.shape[1]:
                continue
            while y <= limit:
                if not hits[y, x]:
                    key = (y + mask.shape[0], skyline[col], col, x)
                    if best is None or key < best[0]:
                        best = (key, x, y, col)
                    break
                y += 1
        if best is None:
            leftover.append(path)
            continue
        _, x, y, col = best
        occupy_mask(sticker_occ, mask, x, y)
        skyline[col] = y + mask.shape[0] + gap
        placements.append(make_placement(path, sticker, 0.0, mask, x, y))
    pending = leftover
    leftover = []
    dummy = np.random.default_rng(seed + 9)
    for path in pending:
        placed = place_path(path, sticker_occ, fmt, size_cm, dummy, scatter=False)
        if placed is None:
            leftover.append(path)
            continue
        placements.append(placed)
    return placements, leftover


def rebuild_occupied(fmt, placements, skip=None):
    occupied = empty_occupancy(fmt)
    for index, item in enumerate(placements):
        if index == skip:
            continue
        occupy_mask(
            occupied,
            item["mask"],
            int(round(mm_to_pack(item["x_mm"]))),
            int(round(mm_to_pack(item["y_mm"]))),
        )
    return occupied


def relax_placements(placements, fmt, seed, steps=4):
    rng = np.random.default_rng(seed)
    items = [dict(item) for item in placements]
    target = mm_to_pack(10.6)
    for _ in range(steps):
        order = list(range(len(items)))
        rng.shuffle(order)
        for index in order:
            item = items[index]
            occupied = rebuild_occupied(fmt, items, skip=index)
            blocked = blocked_for_gap(fmt, occupied)
            mask = item["mask"]
            free = ~collision_map(blocked, mask)
            if not free.any():
                continue
            dist = ndimage.distance_transform_edt(~occupied)
            ys, xs = np.nonzero(free)
            x0 = int(round(mm_to_pack(item["x_mm"])))
            y0 = int(round(mm_to_pack(item["y_mm"])))
            pick = rng.choice(len(ys), size=min(180, len(ys)), replace=False)
            best = None
            for pick_index in pick:
                y = int(ys[pick_index])
                x = int(xs[pick_index])
                region = dist[y : y + mask.shape[0], x : x + mask.shape[1]]
                clearance = float(region[mask].min()) if mask.any() else 0.0
                move = ((x - x0) ** 2 + (y - y0) ** 2) ** 0.5
                score = min(clearance, target) - 0.12 * move
                key = (-score, move)
                if best is None or key < best[0]:
                    best = (key, x, y)
            if best is None:
                continue
            _, x, y = best
            items[index] = make_placement(item["path"], item["sticker"], item["angle"], mask, x, y)
    return center_placements(items, fmt)


def coverage_metrics(placements, fmt):
    occupied = make_occupancy(fmt)
    for item in placements:
        occupy_mask(
            occupied,
            item["mask"],
            int(round(mm_to_pack(item["x_mm"]))),
            int(round(mm_to_pack(item["y_mm"]))),
        )
    usable = occupied.copy()
    margin = max(1, int(round(mm_to_pack(MARGIN_MM))))
    usable[:margin, :] = False
    usable[-margin:, :] = False
    usable[:, :margin] = False
    usable[:, -margin:] = False
    fill = float(usable.mean())
    rows = np.array_split(usable, 4, axis=0)
    cells = []
    for row in rows:
        cells.extend(np.array_split(row, 3, axis=1))
    covered = sum(1 for cell in cells if cell.mean() > 0.04)
    min_x = min(item["content_left"] for item in placements)
    min_y = min(item["content_top"] for item in placements)
    max_x = max(item["content_right"] for item in placements)
    max_y = max(item["content_bottom"] for item in placements)
    bbox = ((max_x - min_x) / 128.0) * ((max_y - min_y) / 190.0)
    centers = [
        (
            (item["content_left"] + item["content_right"]) / 2,
            (item["content_top"] + item["content_bottom"]) / 2,
        )
        for item in placements
    ]
    aligned = 0
    for i, (x1, y1) in enumerate(centers):
        for x2, y2 in centers[i + 1 :]:
            if abs(x1 - x2) < 8.0:
                aligned += 1
            if abs(y1 - y2) < 8.0:
                aligned += 1
    return covered, aligned, bbox, fill


def plan_sheet_sizes(count):
    sizes = []
    left = count
    while left:
        if left <= 9:
            sizes.append(left)
            break
        take = 9 if left - 9 >= 6 else 8
        sizes.append(take)
        left -= take
    return sizes


def deal_sheet_groups(paths, sizes, sticker_mm):
    ranked = sorted(
        paths,
        key=lambda path: int(cached_pack_mask(path, sticker_mm, 0.0).sum()),
        reverse=True,
    )
    buckets = [[] for _ in sizes]
    while ranked:
        placed = False
        for index, limit in enumerate(sizes):
            if len(buckets[index]) < limit and ranked:
                buckets[index].append(ranked.pop(0))
                placed = True
        if not placed:
            break
    return buckets


def best_composed_sheet(fmt, size_cm, paths, seed):
    best = None
    attempts = 6 if len(paths) <= 8 else 4
    for attempt in range(attempts):
        if attempt % 2 == 0:
            placements, leftover = pack_grid_sheet(fmt, size_cm, paths, seed + attempt * 17, cols=2)
        else:
            placements, leftover = pack_scatter_sheet(fmt, size_cm, paths, seed + attempt * 17)
        if leftover or len(placements) != len(paths):
            continue
        relaxed = relax_placements(placements, fmt, seed + attempt * 17 + 5)
        covered, aligned, bbox, fill = coverage_metrics(relaxed, fmt)
        key = (-covered, aligned, -bbox, -fill)
        if best is None or key < best[0]:
            best = (key, relaxed, covered, aligned, bbox, fill)
    return best


def locked_sheet_placements(stickers, size_cm):
    by_name = {path.name: path for path in stickers}
    sticker_mm = size_cm * 10.0
    placements = []
    for name, x_mm, y_mm, angle in LOCKED_SHEET_2:
        path = by_name[name]
        sticker = sticker_image(path)
        mask = cached_pack_mask(path, sticker_mm, angle)
        item = make_placement(path, sticker, angle, mask, 0, 0)
        item["x_mm"] = x_mm
        item["y_mm"] = y_mm
        item.update(content_bounds_mm(mask, x_mm, y_mm))
        placements.append(item)
    return placements


def pack_max_sheet(fmt, size_cm, paths, seed):
    best = None
    attempts = 6 if len(paths) <= 8 else 4
    for attempt in range(attempts):
        # Сначала пробуем вольную раскладку: сетка нужна только если иначе не влезает столько же стикеров.
        if attempt % 2 == 0:
            placements, leftover = pack_scatter_sheet(fmt, size_cm, paths, seed + attempt * 17)
        else:
            placements, leftover = pack_grid_sheet(fmt, size_cm, paths, seed + attempt * 17, cols=2)
        if not placements:
            continue
        relaxed = relax_placements(placements, fmt, seed + attempt * 17 + 5)
        covered, aligned, bbox, fill = coverage_metrics(relaxed, fmt)
        key = (-len(relaxed), aligned, -covered, -bbox, -fill)
        if best is None or key < best[0]:
            best = (key, relaxed, leftover, covered, aligned, bbox, fill)
    return best


def deal_mixed_sheets(paths, sticker_mm, per_sheet=6):
    ranked = sorted(
        paths,
        key=lambda path: int(cached_pack_mask(path, sticker_mm, 0.0).sum()),
        reverse=True,
    )
    sheet_count = max(1, math.ceil(len(ranked) / per_sheet))
    buckets = [[] for _ in range(sheet_count)]
    for index, path in enumerate(ranked):
        buckets[index % sheet_count].append(path)
    return [bucket for bucket in buckets if bucket]


def pack_sheets(fmt, size_cm, stickers):
    if fmt != "A5":
        raise SystemExit(f"Поддерживается только лист A5, получен {fmt}")
    sticker_mm = size_cm * 10.0
    packed = []
    for sheet_index, group in enumerate(deal_mixed_sheets(stickers, sticker_mm)):
        best = pack_max_sheet(
            fmt,
            size_cm,
            group,
            PACK_SEED + 80 + sheet_index * 41,
        )
        if best is None:
            raise SystemExit(f"{fmt} {size_cm} см: не удалось собрать лист")
        _, placements, leftover, covered, aligned, bbox, fill = best
        if leftover or len(placements) != len(group):
            # Если смешанная группа не влезла целиком, добираем максимум и оставляем хвост на следующий проход.
            best = pack_max_sheet(
                fmt,
                size_cm,
                group,
                PACK_SEED + 180 + sheet_index * 41,
            )
            _, placements, leftover, covered, aligned, bbox, fill = best
        packed.append(placements)
        print(
            f"A5 {size_cm} см: лист {sheet_index + 1}, наклеек {len(placements)}, "
            f"клеток {covered}, выравнивание {aligned}, заполнение {fill:.3f}"
        )
        if leftover:
            raise SystemExit(
                f"{fmt} {size_cm} см: лист {sheet_index + 1} не вместил смешанную группу"
            )
    return packed


class PdfDoc:
    def __init__(self):
        self.objects = [None]  # 1-based
        self.icc_id = None

    def add(self, payload):
        self.objects.append(payload)
        return len(self.objects) - 1

    def icc_object(self):
        if self.icc_id is None:
            icc = ICC_PATH.read_bytes()
            compressed = zlib.compress(icc, 9)
            self.icc_id = self.add(
                (
                    f"<< /N 4 /Alternate /DeviceCMYK /Filter /FlateDecode /Length {len(compressed)} >>\n"
                    f"stream\n"
                ).encode("latin1")
                + compressed
                + b"\nendstream"
            )
        return self.icc_id

    def save(self, path, page_ids):
        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        pages_id = self.add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin1"))
        catalog_id = self.add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("latin1"))
        for page_id in page_ids:
            payload = self.objects[page_id]
            self.objects[page_id] = payload.replace(b"/Parent 0 0 R", f"/Parent {pages_id} 0 R".encode("latin1"))
        chunks = [b"%PDF-1.3\n"]
        offsets = [0]
        for index, payload in enumerate(self.objects[1:], start=1):
            offsets.append(sum(len(chunk) for chunk in chunks))
            chunks.append(f"{index} 0 obj\n".encode("latin1"))
            chunks.append(payload)
            chunks.append(b"\nendobj\n")
        xref_pos = sum(len(chunk) for chunk in chunks)
        chunks.append(f"xref\n0 {len(self.objects)}\n".encode("latin1"))
        chunks.append(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            chunks.append(f"{offset:010d} 00000 n \n".encode("latin1"))
        chunks.append(
            f"trailer\n<< /Size {len(self.objects)} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
                "latin1"
            )
        )
        payload = b"".join(chunks)
        tmp = path.with_name(path.stem + ".tmp.pdf")
        tmp.write_bytes(payload)
        try:
            tmp.replace(path)
        except PermissionError:
            fallback = path.with_name(path.stem + "_updated.pdf")
            tmp.replace(fallback)
            print(f"занят, записан рядом: {fallback.name}")


def image_pdf_page(doc, image, width_mm, height_mm):
    cmyk = to_print_cmyk(image)
    raw = cmyk.tobytes()
    compressed = zlib.compress(raw, 9)
    icc_id = doc.icc_object()
    image_id = doc.add(
        (
            f"<< /Type /XObject /Subtype /Image /Width {cmyk.width} /Height {cmyk.height} "
            f"/ColorSpace [/ICCBased {icc_id} 0 R] /BitsPerComponent 8 /Filter /FlateDecode /Length {len(compressed)} >>\n"
            f"stream\n"
        ).encode("latin1")
        + compressed
        + b"\nendstream"
    )
    width_pt = width_mm * PT_PER_MM
    height_pt = height_mm * PT_PER_MM
    content = f"q {width_pt:.4f} 0 0 {height_pt:.4f} 0 0 cm /Im0 Do Q\n".encode("latin1")
    content_id = doc.add(f"<< /Length {len(content)} >>\nstream\n".encode("latin1") + content + b"endstream")
    page_id = doc.add(
        (
            f"<< /Type /Page /Parent 0 0 R /MediaBox [0 0 {width_pt:.4f} {height_pt:.4f}] "
            f"/Resources << /XObject << /Im0 {image_id} 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("latin1")
    )
    return page_id


def cut_pdf_page(doc, fmt, contours):
    page = FORMATS[fmt]
    width_pt = page["width_mm"] * PT_PER_MM
    height_pt = page["height_mm"] * PT_PER_MM
    commands = [
        "1 0 1 RG",
        f"{CUT_STROKE_PT:.3f} w",
        "1 J",
        "1 j",
    ]
    for contour in contours:
        if len(contour) < 2:
            continue
        x0, y0 = contour[0]
        commands.append(f"{x0 * PT_PER_MM:.3f} {(page['height_mm'] - y0) * PT_PER_MM:.3f} m")
        for x, y in contour[1:]:
            commands.append(f"{x * PT_PER_MM:.3f} {(page['height_mm'] - y) * PT_PER_MM:.3f} l")
        commands.append("h S")
    for (x1, y1), (x2, y2) in registration_marks(fmt):
        commands.append(f"{x1 * PT_PER_MM:.3f} {(page['height_mm'] - y1) * PT_PER_MM:.3f} m")
        commands.append(f"{x2 * PT_PER_MM:.3f} {(page['height_mm'] - y2) * PT_PER_MM:.3f} l")
        commands.append("S")
    stream = ("\n".join(commands) + "\n").encode("latin1")
    content_id = doc.add(f"<< /Length {len(stream)} >>\nstream\n".encode("latin1") + stream + b"endstream")
    page_id = doc.add(
        (
            f"<< /Type /Page /Parent 0 0 R /MediaBox [0 0 {width_pt:.4f} {height_pt:.4f}] "
            f"/Resources << >> /Contents {content_id} 0 R >>"
        ).encode("latin1")
    )
    return page_id


def write_image_pdf(path, image, fmt):
    page = FORMATS[fmt]
    doc = PdfDoc()
    page_id = image_pdf_page(doc, image, page["width_mm"], page["height_mm"])
    doc.save(path, [page_id])


def write_cut_pdf(path, fmt, contours):
    doc = PdfDoc()
    page_id = cut_pdf_page(doc, fmt, contours)
    doc.save(path, [page_id])


def write_duplex_pdf(path, fmt, sheets):
    doc = PdfDoc()
    page_ids = []
    page = FORMATS[fmt]
    for sheet in sheets:
        page_ids.append(image_pdf_page(doc, sheet["image"], page["width_mm"], page["height_mm"]))
        page_ids.append(cut_pdf_page(doc, fmt, sheet["contours"]))
    doc.save(path, page_ids)


def write_cut_svg(path, fmt, contours):
    page = FORMATS[fmt]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{page["width_mm"]}mm" height="{page["height_mm"]}mm" '
        f'viewBox="0 0 {page["width_mm"]} {page["height_mm"]}">',
        f'<g id="CutContour" fill="none" stroke="rgb(255,0,255)" stroke-width="{CUT_STROKE_MM:.4f}" '
        f'stroke-linejoin="round" stroke-linecap="round">',
    ]
    for contour in contours:
        if len(contour) < 2:
            continue
        d = "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in contour) + " Z"
        parts.append(f'<path d="{d}"/>')
    for (x1, y1), (x2, y2) in registration_marks(fmt):
        parts.append(f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}"/>')
    parts.append("</g></svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def write_cut_eps(path, fmt, contours):
    page = FORMATS[fmt]
    width_pt = page["width_mm"] * PT_PER_MM
    height_pt = page["height_mm"] * PT_PER_MM
    lines = [
        "%!PS-Adobe-3.0 EPSF-3.0",
        f"%%BoundingBox: 0 0 {int(math.ceil(width_pt))} {int(math.ceil(height_pt))}",
        f"%%HiResBoundingBox: 0 0 {width_pt:.4f} {height_pt:.4f}",
        "%%LanguageLevel: 2",
        "%%Pages: 1",
        "%%EndComments",
        "%%Page: 1 1",
        "1 0 1 setrgbcolor",
        f"{CUT_STROKE_PT:.3f} setlinewidth",
        "1 setlinejoin",
        "1 setlinecap",
    ]
    for contour in contours:
        if len(contour) < 2:
            continue
        x0, y0 = contour[0]
        lines.append("newpath")
        lines.append(f"{x0 * PT_PER_MM:.3f} {(page['height_mm'] - y0) * PT_PER_MM:.3f} moveto")
        for x, y in contour[1:]:
            lines.append(f"{x * PT_PER_MM:.3f} {(page['height_mm'] - y) * PT_PER_MM:.3f} lineto")
        lines.append("closepath")
        lines.append("stroke")
    for (x1, y1), (x2, y2) in registration_marks(fmt):
        lines.append("newpath")
        lines.append(f"{x1 * PT_PER_MM:.3f} {(page['height_mm'] - y1) * PT_PER_MM:.3f} moveto")
        lines.append(f"{x2 * PT_PER_MM:.3f} {(page['height_mm'] - y2) * PT_PER_MM:.3f} lineto")
        lines.append("stroke")
    lines.append("showpage")
    lines.append("%%EOF")
    path.write_text("\n".join(lines) + "\n", encoding="latin1")


def sheet_stem(fmt, kind, index, size_cm):
    base = f"sheet_{fmt}_{kind}_{index:02d}"
    if size_cm == DEFAULT_SIZE_CM:
        return OUT / base
    folder = OUT / f"{size_cm}cm"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / base


def duplex_path(fmt, size_cm):
    name = f"sheet_{fmt}_duplex_for_print.pdf"
    if size_cm == DEFAULT_SIZE_CM:
        return OUT / name
    folder = OUT / f"{size_cm}cm"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def build_layout(fmt, size_cm, stickers, contours_by_name):
    packed_sheets = pack_sheets(fmt, size_cm, stickers)
    sheets_meta = []
    built = []
    sheet_count = len(packed_sheets)
    sticker_mm = size_cm * 10.0
    counts = []
    for sheet_index, placements in enumerate(packed_sheets):
        sheet = new_sheet(fmt)
        draw_print_marks(sheet, fmt)
        contours = []
        placed = []
        for item in placements:
            printed = prepare_print_image(item["sticker"], sticker_mm, item["angle"])
            paste_sticker(sheet, printed, item["x_mm"], item["y_mm"])
            contour = transform_contour_placed(
                contours_by_name[item["path"].name],
                item["x_mm"],
                item["y_mm"],
                sticker_mm,
                STICKER_PX,
                item["angle"],
                printed.size,
            )
            contours.append(contour)
            placed.append(
                {
                    "file": item["path"].name,
                    "xMm": round(item["x_mm"], 3),
                    "yMm": round(item["y_mm"], 3),
                    "sizeMm": sticker_mm,
                    "angleDeg": item["angle"],
                }
            )
        number = sheet_index + 1
        print_stem = sheet_stem(fmt, "print", number, size_cm)
        cut_stem = sheet_stem(fmt, "cut", number, size_cm)
        png_path = Path(str(print_stem) + ".png")
        pdf_path = Path(str(print_stem) + ".pdf")
        cut_pdf = Path(str(cut_stem) + ".pdf")
        cut_svg = Path(str(cut_stem) + ".svg")
        cut_eps = Path(str(cut_stem) + ".eps")
        sheet.save(png_path, "PNG", dpi=(DPI, DPI))
        write_image_pdf(pdf_path, sheet, fmt)
        write_cut_pdf(cut_pdf, fmt, contours)
        write_cut_svg(cut_svg, fmt, contours)
        write_cut_eps(cut_eps, fmt, contours)
        built.append({"image": sheet, "contours": contours})
        sheets_meta.append(
            {
                "index": number,
                "printPng": png_path.relative_to(ROOT).as_posix(),
                "printPdf": pdf_path.relative_to(ROOT).as_posix(),
                    "cutPdf": cut_pdf.relative_to(ROOT).as_posix(),
                    "cutSvg": cut_svg.relative_to(ROOT).as_posix(),
                    "cutEps": cut_eps.relative_to(ROOT).as_posix(),
                "stickers": placed,
                "contours": [
                    [[round(x, 3), round(y, 3)] for x, y in contour] for contour in contours
                ],
            }
        )
        counts.append(len(placements))
        print(f"{fmt} {size_cm} см: лист {number}/{sheet_count}, наклеек {len(placements)}")
    duplex = duplex_path(fmt, size_cm)
    write_duplex_pdf(duplex, fmt, built)
    print_pdf = OUT / f"sheet_{fmt}_print.pdf"
    print_doc = PdfDoc()
    print_pages = [
        image_pdf_page(print_doc, sheet["image"], FORMATS[fmt]["width_mm"], FORMATS[fmt]["height_mm"])
        for sheet in built
    ]
    print_doc.save(print_pdf, print_pages)
    return {
        "format": fmt,
        "sizeCm": size_cm,
        "dpi": DPI,
        "stickerDpi": round(STICKER_PX / (size_cm / 2.54), 1),
        "layout": "scatter",
        "perSheet": max(counts) if counts else 0,
        "marginMm": MARGIN_MM,
        "gapMm": GAP_MM,
        "bleedMm": BLEED_MM,
        "printPdf": print_pdf.relative_to(ROOT).as_posix(),
        "duplexPdf": duplex.relative_to(ROOT).as_posix(),
        "sheets": sheets_meta,
    }


def clear_old_sheets():
    for path in OUT.rglob("sheet_*"):
        if not path.is_file():
            continue
        try:
            path.unlink()
        except PermissionError:
            # Acrobat или просмотрщик может держать PDF открытым.
            print(f"занят, перезапишем позже: {path.name}")
    for folder in OUT.iterdir():
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def main():
    OUT.mkdir(exist_ok=True)
    clear_old_sheets()
    stickers = list_stickers()
    print(f"HD-стикеров: {len(stickers)}")
    contours_by_name = {}
    for path in stickers:
        sticker = Image.open(path).convert("RGBA")
        if sticker.size != (STICKER_PX, STICKER_PX):
            raise SystemExit(f"{path.name}: размер {sticker.size}, нужен {STICKER_PX}x{STICKER_PX}")
        contours_by_name[path.name] = sticker_contour(sticker)
        print(f"контур {path.name}: {len(contours_by_name[path.name])} точек")

    manifest = {
        "dpi": DPI,
        "stickerPx": STICKER_PX,
        "defaultSizeCm": DEFAULT_SIZE_CM,
        "formats": FORMATS,
        "layouts": {},
    }
    for size_cm in SIZES_CM:
        for fmt in ("A5",):
            key = f"{fmt}-{size_cm}"
            manifest["layouts"][key] = build_layout(fmt, size_cm, stickers, contours_by_name)

    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    (OUT / "manifest.js").write_text(
        "window.PRINT_MANIFEST = " + json.dumps(manifest, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    print(f"Готово: {OUT}")


if __name__ == "__main__":
    main()
