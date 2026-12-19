import os
import json
import base64
import urllib.request

# Интеграция с облачным шлюзом GREEN-API (поддерживает и WhatsApp, и MAX)
WA_INSTANCE_ID = (os.environ.get("WA_INSTANCE_ID") or "").strip()
WA_API_TOKEN = (os.environ.get("WA_API_TOKEN") or "").strip()

MAX_INSTANCE_ID = (os.environ.get("MAX_INSTANCE_ID") or "").strip()
MAX_API_TOKEN = (os.environ.get("MAX_API_TOKEN") or "").strip()

# Официальный MAX Bot API (если настроен бот в MAX для приёма уведомлений без VPN)
MAX_BOT_TOKEN = (os.environ.get("MAX_BOT_TOKEN") or "").strip()
MAX_ADMIN_CHAT_ID = (os.environ.get("MAX_ADMIN_CHAT_ID") or "").strip()


def normalize_ru_phone(raw_phone: str) -> str:
    digits = "".join(ch for ch in str(raw_phone) if ch.isdigit())
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    elif len(digits) == 10 and digits.startswith("9"):
        digits = "7" + digits
    return digits if len(digits) == 11 and digits.startswith("7") else ""


def _green_api_send_text(instance_id: str, api_token: str, phone_digits: str, text: str) -> bool:
    if not instance_id or not api_token or not phone_digits:
        return False
    url = f"https://api.green-api.com/waInstance{instance_id}/sendMessage/{api_token}"
    payload = json.dumps({
        "chatId": f"{phone_digits}@c.us",
        "message": text[:3900]
    }).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"[Авто-рассылка шлюз] Ошибка текста на {phone_digits}: {e}")
        return False


def _green_api_send_file(instance_id: str, api_token: str, phone_digits: str, file_path: str, caption: str = "") -> bool:
    if not instance_id or not api_token or not phone_digits or not os.path.exists(file_path):
        return False
    url = f"https://media.green-api.com/waInstance{instance_id}/sendFileByUpload/{api_token}"
    boundary = "----Dekor23Boundary7MA4YWxkTrZu0gW"
    filename = os.path.basename(file_path)
    with open(file_path, "rb") as f:
        file_bytes = f.read()

    parts = []
    for name, val in [("chatId", f"{phone_digits}@c.us"), ("caption", caption[:1000])]:
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{val}\r\n".encode("utf-8"))
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        f"Content-Type: image/jpeg\r\n\r\n".encode("utf-8") + file_bytes + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    try:
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"[Авто-рассылка шлюз] Ошибка фото на {phone_digits}: {e}")
        return False


def auto_deliver_kp_external(phone_raw: str, pitch_text: str, photos: list) -> list:
    """Автоматически отправляет КП + фото в MAX и/или WhatsApp через GREEN-API, если заданы ключи."""
    delivered = []
    phone = normalize_ru_phone(phone_raw)
    if not phone:
        return delivered

    # 1. Пробуем автоматическую отправку в MAX через GREEN-API
    if MAX_INSTANCE_ID and MAX_API_TOKEN:
        if photos:
            ok = _green_api_send_file(MAX_INSTANCE_ID, MAX_API_TOKEN, phone, photos[0], pitch_text)
            for extra in photos[1:3]:
                _green_api_send_file(MAX_INSTANCE_ID, MAX_API_TOKEN, phone, extra, "")
        else:
            ok = _green_api_send_text(MAX_INSTANCE_ID, MAX_API_TOKEN, phone, pitch_text)
        if ok:
            delivered.append("MAX (авто)")

    # 2. Пробуем автоматическую отправку в WhatsApp через GREEN-API
    if WA_INSTANCE_ID and WA_API_TOKEN:
        if photos:
            ok = _green_api_send_file(WA_INSTANCE_ID, WA_API_TOKEN, phone, photos[0], pitch_text)
            for extra in photos[1:3]:
                _green_api_send_file(WA_INSTANCE_ID, WA_API_TOKEN, phone, extra, "")
        else:
            ok = _green_api_send_text(WA_INSTANCE_ID, WA_API_TOKEN, phone, pitch_text)
        if ok:
            delivered.append("WhatsApp (авто)")

    return delivered


def notify_admin_max(text: str) -> bool:
    """Дублирует уведомление в мессенджер MAX владельцу (работает в РФ без VPN)."""
    if not MAX_BOT_TOKEN or not MAX_ADMIN_CHAT_ID:
        return False
    url = f"https://platform-api.max.ru/messages?chat_id={MAX_ADMIN_CHAT_ID}"
    clean_msg = text.replace("<b>", "**").replace("</b>", "**").replace("<i>", "_").replace("</i>", "_")
    payload = json.dumps({"text": clean_msg[:3900], "format": "markdown"}).encode("utf-8")
    try:
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": MAX_BOT_TOKEN,
                "Content-Type": "application/json"
            }
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"[Уведомление MAX] Ошибка: {e}")
        return False
