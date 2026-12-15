import ast
import json
import mimetypes
import os
import re
import urllib.error
import urllib.request
import uuid

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "462773667:AAHfJcEo57DNiZ-7RZ3e_ASHW6uln61C5gw"
BOT_USERNAME = "hedgehokbot"  # Например: craneland_helper_bot
USER_ID = 123046906  # Ваш числовой Telegram ID (можно узнать у @userinfobot)

PACK_SHORT_NAME = f"craneland_grinch_by_{BOT_USERNAME}"
PACK_TITLE = "Заповедный Гринч: Журавлиная Родина"
STICKERS_DIR = "stickers_ready"
PREVIEW_HTML = "preview.html"
# =============================================


def parse_stickers_from_preview(html_path: str) -> list[tuple[str, list[str]]]:
    """Читает массив const stickers = [...] напрямую из preview.html."""
    if not os.path.isfile(html_path):
        raise FileNotFoundError(f"Файл '{html_path}' не найден рядом со скриптом!")

    with open(html_path, "r", encoding="utf-8") as f:
        content = f.read()

    match = re.search(r"const\s+stickers\s*=\s*(\[[\s\S]*?\]);", content)
    if not match:
        raise ValueError("Не удалось найти массив 'const stickers = [...]' в preview.html.")

    raw_list = ast.literal_eval(match.group(1))
    pairs = []
    for item in raw_list:
        fname, _title, emoji_str = item[0], item[1], item[2]
        emojis = [e for e in emoji_str.strip().split() if e] or [emoji_str.strip()]
        pairs.append((os.path.basename(fname), emojis))

    return pairs


def send_multipart_request(method: str, fields: dict, files: dict) -> dict:
    url = "/".join(["https:/", "api.telegram.org", f"bot{BOT_TOKEN}", method])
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

    req = urllib.request.Request(url, data=bytes(body))
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")

    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_text = e.read().decode("utf-8")
        raise RuntimeError(f"Ошибка Telegram API ({e.code}): {error_text}") from e


def main():
    if "ВСТАВЬТЕ" in BOT_TOKEN or "username_" in BOT_USERNAME:
        print("ОШИБКА: Заполните BOT_TOKEN, BOT_USERNAME и USER_ID в начале скрипта!")
        return

    parsed_stickers = parse_stickers_from_preview(PREVIEW_HTML)
    stickers_payload = []
    files_to_upload = {}

    print(f"Найдено стикеров в {PREVIEW_HTML}: {len(parsed_stickers)}")
    for idx, (fname, emojis) in enumerate(parsed_stickers):
        file_path = os.path.join(STICKERS_DIR, fname)
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"Файл '{file_path}' не найден!")

        attach_key = f"file_{idx}"
        files_to_upload[attach_key] = file_path
        stickers_payload.append(
            {
                "sticker": f"attach://{attach_key}",
                "format": "static",
                "emoji_list": emojis,
            }
        )
        print(f"  [{idx + 1}/{len(parsed_stickers)}] {fname} -> {' '.join(emojis)}")

    print(f"\nОтправка набора '{PACK_TITLE}' в Telegram...")
    fields = {
        "user_id": str(USER_ID),
        "name": PACK_SHORT_NAME,
        "title": PACK_TITLE,
        "stickers": json.dumps(stickers_payload, ensure_ascii=False),
    }

    result = send_multipart_request("createNewStickerSet", fields, files_to_upload)

    if result.get("ok"):
        print("\nГотово! Стикерпак успешно создан.")
        link = "/".join(["https:/", "t.me", "addstickers", PACK_SHORT_NAME])
        print(f"Ссылка для добавления: {link}")
    else:
        print("\nНе удалось создать стикерпак:", result)


if __name__ == "__main__":
    main()
