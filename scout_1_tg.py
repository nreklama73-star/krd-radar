import os
import time
import random
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category, is_safe_for_auto_reply, get_clean_pitch, load_history, save_history

MAX_AGE_HOURS = 120
AUTO_SEND_ENABLED = True
MAX_AUTO_REPLIES_PER_RUN = 3
REPLIED_USERS_FILE = "replied_users.txt"

ALLOWED_CHANNEL_KEYWORDS = [
    "чпу", "cnc", "реклам", "макет", "posm", "фасад", "строй", "дизайн",
    "заказ", "подряд", "мебел", "краснодар", "кубан", "юг", "сочи", "новоросс", "анапа", "бизнес", "барахолк", "объявлен"
]

# Внешние публичные поисковые каталоги Telegram-сообщений (работают без подписки на чаты)
PUBLIC_TG_SEARCH_QUERIES = [
    "фрезеровка Краснодар",
    "раскрой композита",
    "вывеска Краснодар",
    "раскрой фанеры Краснодар",
    "фасадные кассеты АКП",
    "полигональные кассеты"
]

GLOBAL_TG_QUERIES = [
    "фрезеровка",
    "раскрой",
    "композит",
    "акп",
    "кассеты",
    "вывеска",
    "объемные буквы",
    "фанера",
    "акрил",
    "оргстекло",
    "вентфасад",
    "искусственный камень",
    "чпу"
]

def run_tg_scout(seen):
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = os.environ.get("TG_SESSION") or ""

    found = []
    replied_users = load_history(REPLIED_USERS_FILE)
    auto_sent_count = 0
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_host = ".".join(["t", "me"])
    checked_count = 0
    total_msgs_scanned = 0
    checked_ids = set()

    if not (api_id and api_hash and session_str):
        print("[Разведчик 1 - TG] Внимание: не заданы секреты TG_API_ID / TG_API_HASH / TG_SESSION")
        return found

    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession
    from telethon.tl.types import User
    from telethon.tl.functions.contacts import SearchRequest

    def process_message(client, msg, source_title, entity, username=None):
        nonlocal auto_sent_count, total_msgs_scanned
        if not msg or not getattr(msg, "text", None) or not getattr(msg, "date", None):
            return
        if msg.date < min_dt:
            return

        total_msgs_scanned += 1

        if username:
            link = f"https://{tg_host}/{username}/{msg.id}"
        else:
            clean_id = str(entity.id).replace("-100", "")
            link = f"https://{tg_host}/c/{clean_id}/{msg.id}"

        if link in seen:
            return

        cleaned = clean_text(msg.text)
        context_text = f"[Источник: {source_title}] {cleaned}"

        if is_relevant(context_text):
            seen.add(link)
            cat = detect_category(context_text)
            sender = getattr(msg, "sender", None)
            is_real_person = isinstance(sender, User) and not getattr(sender, "bot", False)
            sender_id = str(sender.id) if is_real_person else ""
            sender_username = getattr(sender, "username", None) if is_real_person else None

            sender_info = f" | Автор: @{sender_username}" if sender_username else ""
            auto_status = ""

            if (
                AUTO_SEND_ENABLED
                and auto_sent_count < MAX_AUTO_REPLIES_PER_RUN
                and is_real_person
                and sender_id
                and sender_id not in replied_users
                and is_safe_for_auto_reply(cleaned)
            ):
                try:
                    pitch_text = get_clean_pitch(context_text)
                    client.send_message(sender, pitch_text)
                    replied_users.add(sender_id)
                    auto_sent_count += 1
                    auto_status = "\n✅ *АВТОПИЛОТ: Предложение отправлено клиенту в личку!*"
                    time.sleep(random.uniform(10.0, 18.0))
                except Exception as send_err:
                    auto_status = f"\n⚠️ *Автоответ не отправлен:* {send_err}"

            found.append((f"{cat}{auto_status}\n📍 Источник: {source_title}{sender_info}", link, cleaned[:500]))

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            # 1. Проверка всех ваших текущих диалогов и групп
            for dialog in client.iter_dialogs(limit=400):
                title = dialog.name or ""
                title_low = title.lower()
                if "чп краснодар" in title_low or "новости" in title_low or "сводк" in title_low:
                    continue
                entity = dialog.entity
                username = getattr(entity, "username", None)

                if dialog.is_group or (dialog.is_channel and any(kw in title_low for kw in ALLOWED_CHANNEL_KEYWORDS)):
                    if entity.id in checked_ids:
                        continue
                    checked_ids.add(entity.id)
                    checked_count += 1
                    try:
                        for msg in client.iter_messages(entity, limit=250):
                            if msg.date and msg.date < min_dt:
                                break
                            process_message(client, msg, title, entity, username)
                    except Exception:
                        continue

            # 2. Автоматический поиск новых открытых тематических чатов в Telegram и сканирование без вступления
            discovery_terms = ["реклама краснодар", "стройка краснодар", "чпу заказы", "мебельщики краснодар", "дизайнеры краснодар"]
            for d_term in discovery_terms:
                try:
                    res = client(SearchRequest(q=d_term, limit=15))
                    for chat in getattr(res, "chats", []):
                        if chat.id in checked_ids:
                            continue
                        # Сканируем только открытые группы/супергруппы (megagroup), не спам-каналы
                        if not getattr(chat, "megagroup", False):
                            continue
                        checked_ids.add(chat.id)
                        checked_count += 1
                        chat_title = getattr(chat, "title", d_term)
                        chat_user = getattr(chat, "username", None)
                        try:
                            for msg in client.iter_messages(chat, limit=100):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, f"Открытый чат: {chat_title}", chat, chat_user)
                        except Exception:
                            continue
                    time.sleep(1.0)
                except Exception as e:
                    print(f"[Разведчик 1 - TG Discovery] Поиск '{d_term}': {e}")

            # 3. Глобальный поиск по сообщениям
            for query in GLOBAL_TG_QUERIES:
                try:
                    for msg in client.iter_messages(None, search=query, limit=50):
                        if msg.date and msg.date < min_dt:
                            continue
                        chat = msg.chat
                        if not chat:
                            continue
                        chat_title = getattr(chat, "title", None) or getattr(chat, "username", "Поиск TG")
                        chat_user = getattr(chat, "username", None)
                        process_message(client, msg, f"Поиск TG ({chat_title})", chat, chat_user)
                    time.sleep(0.8)
                except Exception as e:
                    print(f"[Разведчик 1 - TG Global] Ошибка по '{query}': {e}")
                    continue

    except Exception as e:
        print(f"[Разведчик 1 - TG] Критическая ошибка сессии Telethon: {e}")

    save_history(replied_users, REPLIED_USERS_FILE)
    print(f"[Разведчик 1 - TG] Площадок: {checked_count} | Прочитано сообщений: {total_msgs_scanned} | Найдено: {len(found)} | Автоответов: {auto_sent_count}")
    return found
