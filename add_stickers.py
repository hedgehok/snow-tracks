import ast
import json
import mimetypes
import os
import re
import struct
import urllib.error
import urllib.parse
import urllib.request
import uuid

def load_env_file(path: str) -> None:
    """Подхватывает локальный .env. Уже заданные переменные окружения не перетирает."""
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, value)


load_env_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Все три значения лежат в .env рядом со скриптом. Этот файл в git не входит.
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
BOT_USERNAME = os.environ.get("BOT_USERNAME", "").strip()
USER_ID = os.environ.get("USER_ID", "").strip()

PACK_SHORT_NAME = f"craneland_grinch_by_{BOT_USERNAME}"
PACK_TITLE = "Заповедный Гринч: Журавлиная Родина"
STICKERS_DIR = "stickers_new"
PREVIEW_HTML = "preview2.html"
SET_LIMIT = 120
FILE_LIMIT = 512 * 1024
# =============================================


def parse_stickers_from_preview(html_path: str) -> list[tuple[str, list[str]]]:
    """Читает массив const stickers = [...] напрямую из preview2.html."""
    if not os.path.isfile(html_path):
        raise FileNotFoundError(f"Файл '{html_path}' не найден рядом со скриптом!")

    with open(html_path, "r", encoding="utf-8") as f:
        content = f.read()

    match = re.search(r"const\s+stickers\s*=\s*(\[[\s\S]*?\]);", content)
    if not match:
        raise ValueError("Не удалось найти массив 'const stickers = [...]' в preview2.html.")

    raw_list = ast.literal_eval(match.group(1))
    pairs = []
    for item in raw_list:
        fname, _title, emoji_str = item[0], item[1], item[2]
        emojis = [e for e in emoji_str.strip().split() if e] or [emoji_str.strip()]
        pairs.append((os.path.basename(fname), emojis))

    return pairs


def png_size(path: str) -> tuple[int, int]:
    with open(path, "rb") as png_file:
        header = png_file.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Файл '{path}' не похож на PNG.")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def api_url(method: str) -> str:
    return "/".join(["https:/", "api.telegram.org", f"bot{BOT_TOKEN}", method])


def send_get_request(method: str, params: dict) -> dict:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(api_url(method) + "?" + query)
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_text = e.read().decode("utf-8")
        raise RuntimeError(f"Ошибка Telegram API ({e.code}): {error_text}") from e


def send_multipart_request(method: str, fields: dict, files: dict) -> dict:
    boundary = uuid.uuid4().hex
    body = bytearray()

    for key, value in fields.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("utf-8"))
        body.extend(f"{value}\r\n".encode("utf-8"))

    for field_name, file_path in files.items():
        filename = os.path.basename(file_path)
        mime_type = mimetypes.guess_type(file_path)[0] or "image/png"
        with open(file_path, "rb") as f:
            file_data = f.read()

        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        body.extend(f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8"))
        body.extend(file_data)
        body.extend(b"\r\n")

    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(api_url(method), data=bytes(body))
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")

    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_text = e.read().decode("utf-8")
        raise RuntimeError(f"Ошибка Telegram API ({e.code}): {error_text}") from e


def main():
    missing = [name for name in ("BOT_TOKEN", "BOT_USERNAME", "USER_ID") if not os.environ.get(name, "").strip()]
    if missing:
        print("ОШИБКА: в .env не хватает " + ", ".join(missing) + ".")
        return
    if not USER_ID.isdigit():
        print("ОШИБКА: USER_ID должен быть числом, без кавычек и пробелов.")
        return

    parsed_stickers = parse_stickers_from_preview(PREVIEW_HTML)
    print(f"Найдено стикеров в {PREVIEW_HTML}: {len(parsed_stickers)}")

    prepared = []
    for idx, (fname, emojis) in enumerate(parsed_stickers):
        file_path = os.path.join(STICKERS_DIR, fname)
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"Файл '{file_path}' не найден!")
        if not emojis or len(emojis) > 20:
            raise ValueError(f"{fname}: нужно от 1 до 20 эмодзи.")
        width, height = png_size(file_path)
        if 512 not in (width, height) or width > 512 or height > 512:
            raise ValueError(f"{fname}: размер {width}x{height}, для Telegram нужна сторона 512.")
        if os.path.getsize(file_path) > FILE_LIMIT:
            raise ValueError(f"{fname}: файл тяжелее 512 КБ.")
        prepared.append((fname, emojis, file_path))
        print(f"  [{idx + 1}/{len(parsed_stickers)}] {fname} -> {' '.join(emojis)}")

    print(f"\nПроверяю набор '{PACK_TITLE}'...")
    current = send_get_request("getStickerSet", {"name": PACK_SHORT_NAME})
    if not current.get("ok"):
        print("Не удалось прочитать существующий набор:", current)
        return

    already = len(current["result"].get("stickers", []))
    print(f"Сейчас в наборе стикеров: {already}")
    if already + len(prepared) > SET_LIMIT:
        print(f"ОШИБКА: после добавления будет {already + len(prepared)}, лимит набора {SET_LIMIT}.")
        return

    added = 0
    for idx, (fname, emojis, file_path) in enumerate(prepared):
        print(f"Добавляю [{idx + 1}/{len(prepared)}] {fname}...")
        fields = {
            "user_id": str(USER_ID),
            "name": PACK_SHORT_NAME,
            "sticker": json.dumps(
                {
                    "sticker": "attach://sticker_file",
                    "format": "static",
                    "emoji_list": emojis,
                },
                ensure_ascii=False,
            ),
        }
        result = send_multipart_request("addStickerToSet", fields, {"sticker_file": file_path})
        if not result.get("ok"):
            print(f"Не удалось добавить {fname}:", result)
            print(f"Успели добавить: {added} из {len(prepared)}.")
            return
        added += 1

    print(f"\nГотово! В набор добавлено стикеров: {added}.")
    link = "/".join(["https:/", "t.me", "addstickers", PACK_SHORT_NAME])
    print(f"Ссылка для добавления: {link}")


if __name__ == "__main__":
    main()
