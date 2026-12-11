import os
import time
import random
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category, is_safe_for_auto_reply, get_clean_pitch, load_history, save_history

MAX_AGE_HOURS = 72
AUTO_SEND_ENABLED = True
MAX_AUTO_REPLIES_PER_RUN = 3
REPLIED_USERS_FILE = "replied_users.txt"

ALLOWED_CHANNEL_KEYWORDS = [
    "чпу", "cnc", "реклам", "макет", "posm", "фасад", "строй", "дизайн", "заказ", "подряд", "мебел"
]

TARGET_PUBLIC_CHATS = [
    "zakaz_chpu",
    "chpu_zakazy",
    "zakazy_reklama",
    "reklama_zakaz_rf",
    "stroika_zakaz_krd",
    "subpodryad_krd",
    "dizain_otdelka_krd",
    "stroitelstvo_krasnodar",
    "reklama_krasnodar",
    "sochi_stroika_remont",
    "arhitektura_zakaz",
    "fasad_zakaz",
    "zakaz_dizain_rf",
    "mebel_zakaz_krd"
]

def run_tg_scout(seen):
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = os.environ.get("TG_SESSION") or ""

    if not (api_id and api_hash and session_str):
        print("[Разведчик 1 - TG] Ошибка: не заданы секреты Telegram")
        return []

    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession

    found = []
    replied_users = load_history(REPLIED_USERS_FILE)
    auto_sent_count = 0
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_host = ".".join(["t", "me"])
    checked_count = 0
    checked_ids = set()

    def scan_entity(client, entity, source_title, username=None):
        nonlocal checked_count, auto_sent_count
        if entity.id in checked_ids:
            return
        checked_ids.add(entity.id)
        checked_count += 1

        try:
            for msg in client.iter_messages(entity, limit=200):
                if not msg.text or not msg.date:
                    continue
                if msg.date < min_dt:
                    break

                if username:
                    link = f"https://{tg_host}/{username}/{msg.id}"
                else:
                    clean_id = str(entity.id).replace("-100", "")
                    link = f"https://{tg_host}/c/{clean_id}/{msg.id}"

                if link in seen:
                    continue

                cleaned = clean_text(msg.text)
                if is_relevant(cleaned):
                    seen.add(link)
                    cat = detect_category(cleaned)
                    sender = msg.sender
                    sender_id = str(getattr(sender, "id", "")) if sender else ""
                    sender_username = getattr(sender, "username", None) if sender else None
                    is_bot_sender = getattr(sender, "bot", False) if sender else True

                    sender_info = f" | Автор: @{sender_username}" if sender_username else ""
                    auto_status = ""

                    if (
                        AUTO_SEND_ENABLED
                        and auto_sent_count < MAX_AUTO_REPLIES_PER_RUN
                        and sender
                        and not is_bot_sender
                        and sender_id
                        and sender_id not in replied_users
                        and is_safe_for_auto_reply(cleaned)
                    ):
                        try:
                            pitch_text = get_clean_pitch(cleaned)
                            client.send_message(sender, pitch_text)
                            replied_users.add(sender_id)
                            auto_sent_count += 1
                            auto_status = "\n✅ *АВТОПИЛОТ: Предложение уже отправлено клиенту в личку!*"
                            time.sleep(random.uniform(12.0, 20.0))
                        except Exception as send_err:
                            auto_status = f"\n⚠️ *Автоответ не отправлен (закрыта личка):* {send_err}"

                    found.append((f"{cat}{auto_status}\n📍 Источник: {source_title}{sender_info}", link, cleaned[:500]))
        except Exception as e:
            print(f"[Разведчик 1 - TG] Пропуск '{source_title}': {e}")

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for dialog in client.iter_dialogs(limit=250):
                title = dialog.name or ""
                title_low = title.lower()
                entity = dialog.entity
                username = getattr(entity, "username", None)

                if dialog.is_group:
                    scan_entity(client, entity, title, username)
                elif dialog.is_channel and any(kw in title_low for kw in ALLOWED_CHANNEL_KEYWORDS):
                    scan_entity(client, entity, title, username)

            for chat_name in TARGET_PUBLIC_CHATS:
                try:
                    entity = client.get_entity(chat_name)
                    scan_entity(client, entity, f"@{chat_name}", chat_name)
                except Exception:
                    continue

    except Exception as e:
        print(f"[Разведчик 1 - TG] Критическая ошибка сессии Telethon: {e}")

    save_history(replied_users, REPLIED_USERS_FILE)
    print(f"[Разведчик 1 - TG] Проверено площадок: {checked_count}, найдено: {len(found)}, автоответов: {auto_sent_count}")
    return found
