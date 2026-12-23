"""Собрать 22 новых стикера «Заповедный Гринч» тем же пайплайном, что и первый набор."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from build_stickers import (
    CANVAS,
    FONT_PATH,
    LIMIT,
    OUTLINE,
    add_outline_and_shadow,
    compose,
    fit_font,
    remove_background,
    save_limited,
    trim,
)

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw" / "new"
OUT = ROOT / "stickers_new"

STICKERS = [
    ("01_ne_karkay.png", "Не каркай!"),
    ("02_s_lyubovyu.png", "С любовью!"),
    ("03_ne_nashel_rys.png", "Опять без рыси..."),
    ("04_v_pokhod.png", "В поход!"),
    ("05_hohot.png", "АХАХА!"),
    ("06_horosho_kak.png", "Хорошо как!"),
    ("07_ne_ponyal_flamingo.png", "Не понял..."),
    ("08_vseh_opredelil.png", "А я всех определил!"),
    ("09_teplo.png", "Тепло!"),
    ("10_klass.png", "Класс!"),
    ("11_nichego_ne_ponyal.png", "Ничего не понял"),
    ("12_oy_ne_mogu.png", "Ой, не могу!"),
    ("13_vecherinka.png", "Вечеринка!"),
    ("14_ty_molodets.png", "Ты молодец!"),
    ("15_spravilsya.png", "Справился!"),
    ("16_ukral_rozhdestvo.png", "Украл Рождество!"),
    ("17_izuchayu_ptits.png", "Изучаю птиц"),
    ("18_etogo_ne_videli.png", "Этого вы ещё не видели!"),
    ("19_ogo_skolko_sledov.png", "Ого, сколько следов!"),
    ("20_bylo_skuchno.png", "Было скучно"),
    ("21_tishe_v_lesu.png", "Тише в лесу!"),
    ("22_pokazhite_sycha.png", "Ну, покажите сыча..."),
]

# Длинные подписи первого набора не мельче 42 px. Эти фразы в одну строку
# становятся меньше, поэтому рисуем их в две строки тем же шрифтом и обводкой.
WRAPS = {
    "08_vseh_opredelil.png": ("А я всех", "определил!"),
    "18_etogo_ne_videli.png": ("Этого вы ещё", "не видели!"),
    "19_ogo_skolko_sledov.png": ("Ого, сколько", "следов!"),
    "22_pokazhite_sycha.png": ("Ну, покажите", "сыча..."),
}


def load_font(size):
    font = ImageFont.truetype(str(FONT_PATH), size)
    font.set_variation_by_axes([700])
    return font


def draw_caption_lines(canvas, lines):
    stroke = 5
    size = min(fit_font(line, CANVAS - 28, stroke).size for line in lines)
    font = load_font(size)
    metrics = []
    for line in lines:
        bbox = font.getbbox(line, stroke_width=stroke)
        metrics.append((line, bbox, bbox[2] - bbox[0], bbox[3] - bbox[1]))

    gap = 4
    total_h = sum(item[3] for item in metrics) + gap * (len(metrics) - 1)
    y_cursor = CANVAS - 10 - total_h
    draw = ImageDraw.Draw(canvas)
    for line, bbox, width, height in metrics:
        x = (CANVAS - width) // 2 - bbox[0]
        y = y_cursor - bbox[1]
        draw.text(
            (x, y),
            line,
            font=font,
            fill=(255, 252, 246, 255),
            stroke_width=stroke + 3,
            stroke_fill=(255, 255, 255, 255),
        )
        draw.text(
            (x, y),
            line,
            font=font,
            fill=(255, 250, 242, 255),
            stroke_width=stroke,
            stroke_fill=(24, 42, 34, 255),
        )
        y_cursor += height + gap
    return size, total_h


def compose_wrapped(source, lines):
    cut = trim(remove_background(source))
    stroke = 5
    size = min(fit_font(line, CANVAS - 28, stroke).size for line in lines)
    font = load_font(size)
    line_heights = [
        font.getbbox(line, stroke_width=stroke)[3] - font.getbbox(line, stroke_width=stroke)[1]
        for line in lines
    ]
    text_band = sum(line_heights) + 4 * (len(lines) - 1) + 22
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
    draw_caption_lines(canvas, lines)
    return canvas


def main():
    OUT.mkdir(exist_ok=True)
    for name, caption in STICKERS:
        source_path = RAW / name
        if not source_path.exists():
            raise SystemExit(f"Нет исходника: {source_path}")
        source = Image.open(source_path)
        if name in WRAPS:
            sticker = compose_wrapped(source, WRAPS[name])
        else:
            sticker = compose(source, caption)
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
