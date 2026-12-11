import os
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category

MAX_AGE_HOURS = 72  # Смотрим за последние 3 дня, чтобы сразу собрать свежие заказы из новых групп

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
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_host = ".".join(["t", "me"])
    checked_groups = 0

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            # Проходим по ВСЕМ диалогам (включая папку Архив), берем только живые группы
            for dialog in client.iter_dialogs(limit=250):
                if not dialog.is_group:
                    continue

                checked_groups += 1
                entity = dialog.entity
                username = getattr(entity, "username", None)
                chat_title = dialog.name or "Без названия"

                try:
                    for msg in client.iter_messages(entity, limit=80):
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
                            sender_info = ""
                            if msg.sender and getattr(msg.sender, "username", None):
                                sender_info = f" | Автор: @{msg.sender.username}"
                            found.append((f"{cat}\n📍 Источник: {chat_title}{sender_info}", link, cleaned[:500]))
                except Exception as e:
                    print(f"[Разведчик 1 - TG] Пропуск группы '{chat_title}': {e}")
                    continue

    except Exception as e:
        print(f"[Разведчик 1 - TG] Критическая ошибка сессии Telethon: {e}")

    print(f"[Разведчик 1 - TG] Проверено живых групп: {checked_groups}, найдено: {len(found)}")
    return found
