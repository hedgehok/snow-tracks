import ast
import json
import mimetypes
import os
import re
import urllib.error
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
    missing = [name for name in ("BOT_TOKEN", "BOT_USERNAME", "USER_ID") if not os.environ.get(name, "").strip()]
    if missing:
        print("ОШИБКА: в .env не хватает " + ", ".join(missing) + ".")
        return
    if not USER_ID.isdigit():
        print("ОШИБКА: USER_ID должен быть числом, без кавычек и пробелов.")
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
