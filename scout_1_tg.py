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

GLOBAL_TG_QUERIES = [
    "фрезеровка Краснодар",
    "раскрой Краснодар",
    "ЧПУ Краснодар",
    "композит Краснодар",
    "вывеска Краснодар",
    "акрил Краснодар",
    "ПВХ резка Краснодар",
    "фанера раскрой Краснодар",
    "фрезеровка Сочи",
    "композит Сочи Адлер",
    "вывеска Сочи",
    "фрезеровка Новороссийск",
    "реклама Новороссийск Анапа",
    "фрезеровка Геленджик",
    "раскрой Армавир",
    "развертка кассет",
    "полигональные кассеты",
    "пазовка АКП",
    "посоветуйте рекламщиков Краснодар",
    "посоветуйте цех Краснодар"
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
    from telethon.tl.types import User

    found = []
    replied_users = load_history(REPLIED_USERS_FILE)
    auto_sent_count = 0
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_host = ".".join(["t", "me"])
    checked_count = 0
    checked_ids = set()

    def process_message(client, msg, source_title, entity, username=None):
        nonlocal auto_sent_count
        if not msg.text or not msg.date:
            return
        if msg.date < min_dt:
            return

        if username:
            link = f"https://{tg_host}/{username}/{msg.id}"
        else:
            clean_id = str(entity.id).replace("-100", "")
            link = f"https://{tg_host}/c/{clean_id}/{msg.id}"

        if link in seen:
            return

        cleaned = clean_text(msg.text)
        if is_relevant(cleaned):
            seen.add(link)
            cat = detect_category(cleaned)
            sender = msg.sender
            is_real_person = isinstance(sender, User) and not getattr(sender, "bot", False)
            sender_id = str(sender.id) if is_real_person else ""
            sender_username = getattr(sender, "username", None) if is_real_person else None

            sender_info = f" | Автор: @{sender_username}" if sender_username else ""
            auto_status = ""

            # Пишем ТОЛЬКО реальным людям (User), никогда не пишем каналам и ботам
            if (
                AUTO_SEND_ENABLED
                and auto_sent_count < MAX_AUTO_REPLIES_PER_RUN
                and is_real_person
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

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for dialog in client.iter_dialogs(limit=250):
                title = dialog.name or ""
                title_low = title.lower()
                if "чп краснодар" in title_low or "новости" in title_low:
                    continue
                entity = dialog.entity
                username = getattr(entity, "username", None)

                if dialog.is_group or (dialog.is_channel and any(kw in title_low for kw in ALLOWED_CHANNEL_KEYWORDS)):
                    if entity.id in checked_ids:
                        continue
                    checked_ids.add(entity.id)
                    checked_count += 1
                    try:
                        for msg in client.iter_messages(entity, limit=150):
                            if msg.date and msg.date < min_dt:
                                break
                            process_message(client, msg, title, entity, username)
                    except Exception:
                        continue

            for query in GLOBAL_TG_QUERIES:
                try:
                    for msg in client.iter_messages(None, search=query, limit=25):
                        if msg.date and msg.date < min_dt:
                            continue
                        chat = msg.chat
                        if not chat:
                            continue
                        chat_title = getattr(chat, "title", None) or getattr(chat, "username", "Глобальный поиск TG")
                        chat_user = getattr(chat, "username", None)
                        process_message(client, msg, f"Поиск TG ({chat_title})", chat, chat_user)
                    time.sleep(1.0)
                except Exception as e:
                    print(f"[Разведчик 1 - TG Global] Ошибка по '{query}': {e}")
                    continue

    except Exception as e:
        print(f"[Разведчик 1 - TG] Критическая ошибка сессии Telethon: {e}")

    save_history(replied_users, REPLIED_USERS_FILE)
    print(f"[Разведчик 1 - TG] Проверено площадок: {checked_count} + {len(GLOBAL_TG_QUERIES)} запросов по краю, найдено: {len(found)}, автоответов: {auto_sent_count}")
    return found
