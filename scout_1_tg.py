import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category

# Дополнительные открытые чаты для проверки (помимо всех ваших подписок)
EXTRA_PUBLIC_CHATS = [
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
    "fasad_zakaz"
]

MAX_AGE_HOURS = 48

def run_tg_scout(seen):
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = os.environ.get("TG_SESSION") or ""

    if not (api_id and api_hash and session_str):
        print("[Разведчик 1 - TG] Ошибка: не заданы TG_API_ID, TG_API_HASH или TG_SESSION")
        return []

    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession

    found = []
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_host = ".".join(["t", "me"])
    checked_dialogs = 0

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            # 1. Автоматически проверяем ВСЕ группы и каналы из ваших диалогов
            for dialog in client.iter_dialogs(limit=100):
                if not (dialog.is_group or dialog.is_channel):
                    continue
                checked_dialogs += 1
                entity = dialog.entity
                username = getattr(entity, "username", None)
                chat_title = dialog.name or "Без названия"

                try:
                    for msg in client.iter_messages(entity, limit=50):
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
                    print(f"[Разведчик 1 - TG] Пропуск диалога '{chat_title}': {e}")
                    continue

            # 2. Дополнительно проверяем открытые ники из списка EXTRA_PUBLIC_CHATS
            for chat in EXTRA_PUBLIC_CHATS:
                try:
                    entity = client.get_entity(chat)
                    checked_dialogs += 1
                    for msg in client.iter_messages(entity, limit=40):
                        if not msg.text or not msg.date:
                            continue
                        if msg.date < min_dt:
                            break

                        link = f"https://{tg_host}/{chat}/{msg.id}"
                        if link in seen:
                            continue

                        cleaned = clean_text(msg.text)
                        if is_relevant(cleaned):
                            seen.add(link)
                            cat = detect_category(cleaned)
                            sender_info = ""
                            if msg.sender and getattr(msg.sender, "username", None):
                                sender_info = f" | Автор: @{msg.sender.username}"
                            found.append((f"{cat}\n📍 Источник: @{chat}{sender_info}", link, cleaned[:500]))
                except Exception:
                    continue

    except Exception as e:
        print(f"[Разведчик 1 - TG] Критическая ошибка сессии Telethon: {e}")

    print(f"[Разведчик 1 - TG] Проверено чатов/каналов: {checked_dialogs}, найдено: {len(found)}")
    return found
