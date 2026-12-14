import os
import time
import random
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category, is_safe_for_auto_reply, get_clean_pitch, load_history, save_history

MAX_AGE_HOURS = 168
AUTO_SEND_ENABLED = True
MAX_AUTO_REPLIES_PER_RUN = 3
REPLIED_USERS_FILE = "replied_users.txt"

ALLOWED_CHANNEL_KEYWORDS = [
    "чпу", "cnc", "реклам", "макет", "posm", "фасад", "строй", "дизайн",
    "заказ", "подряд", "мебел", "краснодар", "кубан", "юг", "сочи", "новоросс", "анапа",
    "бизнес", "барахолк", "объявлен", "подарк", "сувенир", "гравировк", "вывеск", "наружк", "коммерц"
]

GLOBAL_TG_QUERIES = [
    "кто режет пвх",
    "кто режет акрил",
    "кто режет фанеру",
    "кто режет композит",
    "кто режет акп",
    "фрезеровка краснодар",
    "раскрой краснодар",
    "раскрой композита",
    "фрезеровка акп",
    "пазовка акп",
    "фасадные кассеты",
    "вывеска краснодар",
    "кто делает вывески",
    "объемные буквы краснодар",
    "раскрой фанеры краснодар",
    "резка акрила краснодар",
    "оргстекло краснодар",
    "вентфасад краснодар",
    "чпу краснодар",
    "подарок руководителю краснодар",
    "подарок шефу краснодар",
    "что подарить руководителю",
    "оригинальный подарок краснодар",
    "именной подарок краснодар",
    "гравировка краснодар"
]

def run_tg_scout(seen):
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = (os.environ.get("TG_SESSION") or "").strip()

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
    from telethon.tl.functions.channels import GetFullChannelRequest

    def process_message(client, msg, source_title, entity, username=None, me_id=None):
        nonlocal auto_sent_count, total_msgs_scanned
        if not msg or not getattr(msg, "text", None) or not getattr(msg, "date", None):
            return
        if msg.date < min_dt:
            return
        if isinstance(entity, User) or getattr(entity, "bot", False):
            return
        sender = getattr(msg, "sender", None)
        if sender and getattr(sender, "bot", False):
            return
        if me_id and sender and getattr(sender, "id", None) == me_id:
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
                    time.sleep(random.uniform(12.0, 20.0))
                except Exception as send_err:
                    auto_status = f"\n⚠️ *Автоответ не отправлен:* {send_err}"

            found.append((f"{cat}{auto_status}\n📍 Источник: {source_title}{sender_info}", link, cleaned[:500]))

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            me = client.get_me()
            me_id = getattr(me, "id", None)

            for dialog in client.iter_dialogs(limit=400):
                title = dialog.name or ""
                title_low = title.lower()
                if any(bad in title_low for bad in ["чп краснодар", "новости", "сводк", "дтп", "афиша"]):
                    continue
                entity = dialog.entity
                if isinstance(entity, User) or getattr(entity, "bot", False):
                    continue
                username = getattr(entity, "username", None)

                if dialog.is_group:
                    if entity.id not in checked_ids:
                        checked_ids.add(entity.id)
                        checked_count += 1
                        try:
                            for msg in client.iter_messages(entity, limit=250):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, title, entity, username, me_id)
                        except Exception:
                            pass

                elif dialog.is_channel and any(kw in title_low for kw in ALLOWED_CHANNEL_KEYWORDS):
                    if entity.id not in checked_ids:
                        checked_ids.add(entity.id)
                        checked_count += 1
                        try:
                            for msg in client.iter_messages(entity, limit=120):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, title, entity, username, me_id)
                        except Exception:
                            pass
                    # Проверяем привязанный чат комментариев канала
                    try:
                        full = client(GetFullChannelRequest(channel=entity))
                        linked_id = getattr(full.full_chat, "linked_chat_id", None)
                        if linked_id and linked_id not in checked_ids:
                            checked_ids.add(linked_id)
                            checked_count += 1
                            disc_entity = client.get_entity(linked_id)
                            disc_user = getattr(disc_entity, "username", None)
                            for msg in client.iter_messages(disc_entity, limit=200):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, f"Комментарии: {title}", disc_entity, disc_user, me_id)
                    except Exception:
                        pass

            discovery_terms = [
                "рекламщики юга", "наружная реклама краснодар", "наружная реклама чат",
                "печать краснодар", "полиграфия краснодар", "рекламное производство",
                "чпу фрезеровка чат", "мебельщики краснодар", "мебельщики юфо",
                "дизайнеры краснодар", "фасадчики краснодар", "строители краснодар",
                "ремонт краснодар чат", "отделка краснодар", "коммерческая недвижимость краснодар",
                "бизнес краснодар чат", "предприниматели краснодар", "подарки краснодар"
            ]
            for d_term in discovery_terms:
                try:
                    res = client(SearchRequest(q=d_term, limit=20))
                    for chat in getattr(res, "chats", []):
                        if chat.id in checked_ids:
                            continue
                        if not getattr(chat, "megagroup", False):
                            continue
                        checked_ids.add(chat.id)
                        checked_count += 1
                        chat_title = getattr(chat, "title", d_term)
                        chat_user = getattr(chat, "username", None)
                        try:
                            for msg in client.iter_messages(chat, limit=150):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, f"Открытый чат: {chat_title}", chat, chat_user, me_id)
                        except Exception:
                            continue
                    time.sleep(1.5)
                except Exception as e:
                    print(f"[Разведчик 1 - TG Discovery] Поиск '{d_term}': {e}")

            for query in GLOBAL_TG_QUERIES:
                try:
                    for msg in client.iter_messages(None, search=query, limit=60):
                        if msg.date and msg.date < min_dt:
                            continue
                        chat = msg.chat
                        if not chat or isinstance(chat, User) or getattr(chat, "bot", False):
                            continue
                        chat_title = getattr(chat, "title", None) or getattr(chat, "username", "Поиск TG")
                        chat_user = getattr(chat, "username", None)
                        process_message(client, msg, f"Поиск TG ({chat_title})", chat, chat_user, me_id)
                    time.sleep(1.2)
