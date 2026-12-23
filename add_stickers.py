import ast
import json
import mimetypes
import os
import re
import ssl
import struct
import time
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
OLD_PREVIEW_HTML = "preview.html"
SET_LIMIT = 120
FILE_LIMIT = 512 * 1024
REQUEST_ATTEMPTS = 5
# =============================================

NETWORK_ERRORS = (urllib.error.URLError, TimeoutError, ssl.SSLError, ConnectionError)


def parse_stickers_from_preview(html_path: str) -> list[tuple[str, list[str]]]:
    """Читает массив const stickers = [...] напрямую из preview-страницы."""
    if not os.path.isfile(html_path):
        raise FileNotFoundError(f"Файл '{html_path}' не найден рядом со скриптом!")

    with open(html_path, "r", encoding="utf-8") as f:
        content = f.read()

    match = re.search(r"const\s+stickers\s*=\s*(\[[\s\S]*?\]);", content)
    if not match:
        raise ValueError(f"Не удалось найти массив 'const stickers = [...]' в {html_path}.")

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


def normalize_emoji(value: str) -> str:
    return (value or "").replace("\ufe0f", "").replace(" ", "")


def emoji_matches(actual: str, expected: list[str]) -> bool:
    """Telegram в поле emoji обычно отдаёт первый эмодзи стикера, иногда всю связку."""
    actual_n = normalize_emoji(actual)
    expected_n = [normalize_emoji(item) for item in expected if item]
    if not actual_n or not expected_n:
        return False
    joined = "".join(expected_n)
    return actual_n in {expected_n[0], joined} or actual_n.startswith(expected_n[0])


def api_url(method: str) -> str:
    return "/".join(["https:/", "api.telegram.org", f"bot{BOT_TOKEN}", method])


def urlopen_with_retry(req: urllib.request.Request, timeout: int = 60, attempts: int = REQUEST_ATTEMPTS):
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError:
            raise
        except NETWORK_ERRORS as error:
            last_error = error
            if attempt == attempts:
                break
            wait = min(2 * attempt, 8)
            print(f"Сеть оборвалась, повтор {attempt}/{attempts} через {wait} с...")
            time.sleep(wait)
    raise last_error


def send_get_request(method: str, params: dict) -> dict:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(api_url(method) + "?" + query)
    try:
        with urlopen_with_retry(req) as response:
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
        # POST не повторяем вслепую: Telegram мог уже принять стикер, а ответ оборвался.
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_text = e.read().decode("utf-8")
        raise RuntimeError(f"Ошибка Telegram API ({e.code}): {error_text}") from e


def read_sticker_set() -> list[dict]:
    current = send_get_request("getStickerSet", {"name": PACK_SHORT_NAME})
    if not current.get("ok"):
        raise RuntimeError(f"Не удалось прочитать существующий набор: {current}")
    return current["result"].get("stickers", [])


def already_added_count(stickers: list[dict], prepared: list[tuple[str, list[str], str]], old_count: int) -> int:
    extra = len(stickers) - old_count
    if extra < 0:
        raise RuntimeError(
            f"В наборе {len(stickers)} стикеров, а в первом наборе ожидалось {old_count}."
        )
    if extra > len(prepared):
        raise RuntimeError(
            f"В наборе уже {len(stickers)} стикеров, больше чем {old_count} + {len(prepared)}."
        )

    for index in range(extra):
        actual = stickers[old_count + index].get("emoji", "")
        expected = prepared[index][1]
        if not emoji_matches(actual, expected):
            raise RuntimeError(
                "Набор уже менялся не по порядку preview2.html. "
                f"На позиции {old_count + index + 1} эмодзи {actual!r}, ожидался {expected[0]!r}."
            )
    return extra


def add_one(emojis: list[str], file_path: str) -> None:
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
        raise RuntimeError(f"Telegram не принял стикер: {result}")


def confirm_added(prepared: list[tuple[str, list[str], str]], old_count: int, number: int) -> bool:
    stickers = read_sticker_set()
    return already_added_count(stickers, prepared, old_count) >= number


def main():
    missing = [name for name in ("BOT_TOKEN", "BOT_USERNAME", "USER_ID") if not os.environ.get(name, "").strip()]
    if missing:
        print("ОШИБКА: в .env не хватает " + ", ".join(missing) + ".")
        return
    if not USER_ID.isdigit():
        print("ОШИБКА: USER_ID должен быть числом, без кавычек и пробелов.")
        return

    parsed_stickers = parse_stickers_from_preview(PREVIEW_HTML)
    old_count = len(parse_stickers_from_preview(OLD_PREVIEW_HTML))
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
    try:
        stickers = read_sticker_set()
        skip = already_added_count(stickers, prepared, old_count)
    except (RuntimeError, *NETWORK_ERRORS) as error:
        print("ОШИБКА:", error)
        return

    print(f"Сейчас в наборе стикеров: {len(stickers)}")
    if skip:
        print(f"Уже добавлены первые {skip} новых стикеров, продолжаю со следующего.")
    remaining = prepared[skip:]
    if not remaining:
        print("Все новые стикеры уже есть в наборе.")
        link = "/".join(["https:/", "t.me", "addstickers", PACK_SHORT_NAME])
        print(f"Ссылка для добавления: {link}")
        return
    if len(stickers) + len(remaining) > SET_LIMIT:
        print(f"ОШИБКА: после добавления будет {len(stickers) + len(remaining)}, лимит набора {SET_LIMIT}.")
        return

    added = 0
    for offset, (fname, emojis, file_path) in enumerate(remaining):
        number = skip + offset + 1
        print(f"Добавляю [{number}/{len(prepared)}] {fname}...")
        last_error = None
        for attempt in range(1, REQUEST_ATTEMPTS + 1):
            try:
                add_one(emojis, file_path)
                last_error = None
                break
            except (RuntimeError, *NETWORK_ERRORS) as error:
                last_error = error
                try:
                    if confirm_added(prepared, old_count, number):
                        print(f"{fname} уже есть в наборе, продолжаю.")
                        last_error = None
                        break
                except (RuntimeError, *NETWORK_ERRORS):
                    pass
                if attempt == REQUEST_ATTEMPTS:
                    break
                wait = min(2 * attempt, 8)
                print(f"Не удалось добавить {fname}, повтор {attempt}/{REQUEST_ATTEMPTS} через {wait} с...")
                time.sleep(wait)
        if last_error is not None:
            print("ОШИБКА:", last_error)
            print(f"Успели добавить в этом запуске: {added} из {len(remaining)}.")
            print("Запустите скрипт ещё раз: уже добавленные стикеры он пропустит.")
            return
        added += 1
        time.sleep(0.4)

    print(f"\nГотово! В набор добавлено стикеров: {added}.")
    link = "/".join(["https:/", "t.me", "addstickers", PACK_SHORT_NAME])
    print(f"Ссылка для добавления: {link}")


if __name__ == "__main__":
    main()
