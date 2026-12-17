import os
import time
import random
from datetime import datetime, timedelta, timezone
from analyzer import (
    clean_text,
    is_relevant,
    detect_category,
    is_safe_for_auto_reply,
    get_clean_pitch,
    get_text_fingerprint,
    load_history,
    save_history,
)

MAX_AGE_HOURS = 72
AUTO_SEND_ENABLED = True
MAX_AUTO_REPLIES_PER_RUN = 3
REPLIED_USERS_FILE = "replied_users.txt"

# Убрали "барахолк" и "объявлен", оставили только профильные деловые и ресторанные чаты
ALLOWED_CHANNEL_KEYWORDS = [
    "чпу", "cnc", "реклам", "макет", "posm", "фасад", "строй", "дизайн",
    "подряд", "мебел", "краснодар", "кубан", "юг", "сочи", "новоросс", "анапа",
    "вывеск", "наружк", "коммерц", "ресторан", "общепит", "horeca", "хорека", "шеф"
]

# Запрещённые названия групп (барахолки, работа, новости)
BAD_CHAT_KEYWORDS = [
    "барахолк", "объявлен", "ваканс", "работа", "подработк", "разнорабоч",
    "чп краснодар", "новости", "сводк", "дтп", "афиша", "знакомств"
]

# Поисковые запросы строго по двум направлениям: ЧПУ-раскрой/фасады и посуда HoReCa
GLOBAL_TG_QUERIES = [
    # Тема 1: ЧПУ-раскрой и 3D-фасады
    "кто режет пвх", "кто режет акрил", "кто режет фанеру", "кто режет композит", "кто режет акп",
    "фрезеровка краснодар", "раскрой краснодар", "раскрой композита", "фрезеровка акп", "пазовка акп",
    "фасадные кассеты", "вывеска краснодар", "объемные буквы краснодар",
    "раскрой фанеры краснодар", "резка акрила краснодар", "оргстекло краснодар", "вентфасад краснодар",
    "чпу краснодар", "услуги чпу краснодар",

    # Тема 2: Посуда из дерева / шашлычные подносы / стейк-доски для HoReCa
    "доски для подачи краснодар", "доски для стейков", "шашлычный поднос",
    "блюдо для шашлыка", "посуда из дерева для ресторанов", "деревянная посуда краснодар",
    "менажницы на заказ", "подносы из дерева на заказ", "доски с логотипом", "посуда horeca"
]

DISCOVERY_TERMS = [
    "рекламщики юга", "наружная реклама краснодар", "наружная реклама чат",
    "рекламное производство", "чпу фрезеровка чат", "мебельщики краснодар",
    "дизайнеры краснодар", "фасадчики краснодар", "строители краснодар",
    "рестораторы краснодар", "общепит краснодар", "шеф повара краснодар", "horeca юг"
]


def run_tg_scout(seen):
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = (os.environ.get("TG_SESSION") or "").strip()
    found, replied_users = [], load_history(REPLIED_USERS_FILE)
    auto_sent_count, checked_count, total_msgs_scanned = 0, 0, 0
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_base = "https://t.me"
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
        if not msg or not getattr(msg, "text", None) or not getattr(msg, "date", None) or msg.date < min_dt:
            return
        if isinstance(entity, User) or getattr(entity, "bot", False):
            return
        if any(bad in source_title.lower() for bad in BAD_CHAT_KEYWORDS):
            return

        sender = getattr(msg, "sender", None)
        if sender and (getattr(sender, "bot", False) or (me_id and getattr(sender, "id", None) == me_id)):
            return

        total_msgs_scanned += 1
        link = f"{tg_base}/{username}/{msg.id}" if username else f"{tg_base}/c/{str(entity.id).replace('-100', '')}/{msg.id}"
        if link in seen:
            return

        cleaned = clean_text(msg.text)
        txt_hash = get_text_fingerprint(cleaned)
        if txt_hash and txt_hash in seen:
            seen.add(link)
            return

        context_text = f"[Источник: {source_title}] {cleaned}"
        if is_relevant(context_text):
            seen.add(link)
            if txt_hash:
                seen.add(txt_hash)

            cat = detect_category(context_text)
            is_person = isinstance(sender, User) and not getattr(sender, "bot", False)
            sender_id = str(sender.id) if is_person else ""
            sender_un = getattr(sender, "username", None) if is_person else None
            sender_info = f" | Автор: @{sender_un}" if sender_un else ""
            auto_status = ""

            if (
                AUTO_SEND_ENABLED
                and auto_sent_count < MAX_AUTO_REPLIES_PER_RUN
                and is_person
                and sender_id
                and sender_id not in replied_users
                and is_safe_for_auto_reply(cleaned)
            ):
                try:
                    client.send_message(sender, get_clean_pitch(context_text))
                    replied_users.add(sender_id)
                    auto_sent_count += 1
                    auto_status = "\n✅ *АВТОПИЛОТ: Предложение отправлено клиенту в личку!*"
                    time.sleep(random.uniform(12.0, 20.0))
                except Exception as send_err:
                    auto_status = f"\n⚠️ *Автоответ не отправлен:* {send_err}"

            found.append((f"{cat}{auto_status}\n📍 Источник: {source_title}{sender_info}", link, cleaned[:500]))

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            me_id = getattr(client.get_me(), "id", None)
            for dialog in client.iter_dialogs(limit=400):
                title = dialog.name or ""
                title_low = title.lower()
                if any(bad in title_low for bad in BAD_CHAT_KEYWORDS):
                    continue
                entity = dialog.entity
                if isinstance(entity, User) or getattr(entity, "bot", False):
                    continue
                username = getattr(entity, "username", None)
                if dialog.is_group and entity.id not in checked_ids:
                    checked_ids.add(entity.id)
                    checked_count += 1
                    try:
                        for msg in client.iter_messages(entity, limit=200):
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
                            for msg in client.iter_messages(entity, limit=100):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, title, entity, username, me_id)
                        except Exception:
                            pass
                    try:
                        full = client(GetFullChannelRequest(channel=entity))
                        linked_id = getattr(full.full_chat, "linked_chat_id", None)
                        if linked_id and linked_id not in checked_ids:
                            checked_ids.add(linked_id)
                            checked_count += 1
                            disc = client.get_entity(linked_id)
                            for msg in client.iter_messages(disc, limit=150):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, f"Комментарии: {title}", disc, getattr(disc, "username", None), me_id)
                    except Exception:
                        pass

            for d_term in DISCOVERY_TERMS:
                try:
                    res = client(SearchRequest(q=d_term, limit=15))
                    for chat in getattr(res, "chats", []):
                        chat_title = getattr(chat, "title", d_term)
                        if chat.id in checked_ids or not getattr(chat, "megagroup", False):
                            continue
                        if any(bad in chat_title.lower() for bad in BAD_CHAT_KEYWORDS):
                            continue
                        checked_ids.add(chat.id)
                        checked_count += 1
                        try:
                            for msg in client.iter_messages(chat, limit=120):
                                if msg.date and msg.date < min_dt:
                                    break
                                process_message(client, msg, f"Открытый чат: {chat_title}", chat, getattr(chat, "username", None), me_id)
                        except Exception:
                            continue
                    time.sleep(1.5)
                except Exception as e:
                    print(f"[Разведчик 1 - TG Discovery] Поиск '{d_term}': {e}")

            for query in GLOBAL_TG_QUERIES:
                try:
                    for msg in client.iter_messages(None, search=query, limit=50):
                        if msg.date and msg.date < min_dt:
                            continue
                        chat = msg.chat
                        if not chat or isinstance(chat, User) or getattr(chat, "bot", False):
                            continue
                        chat_title = getattr(chat, "title", None) or getattr(chat, "username", "Поиск TG")
                        if any(bad in chat_title.lower() for bad in BAD_CHAT_KEYWORDS):
                            continue
                        process_message(client, msg, f"Поиск TG ({chat_title})", chat, getattr(chat, "username", None), me_id)
                    time.sleep(1.2)
                except Exception as e:
                    print(f"[Разведчик 1 - TG Global] Ошибка по '{query}': {e}")
    except Exception as e:
        print(f"[Разведчик 1 - TG] Критическая ошибка сессии Telethon: {e}")

    save_history(replied_users, REPLIED_USERS_FILE)
    print(f"[Разведчик 1 - TG] Площадок: {checked_count} | Прочитано сообщений: {total_msgs_scanned} | Найдено: {len(found)} | Автоответов: {auto_sent_count}")
    return found
