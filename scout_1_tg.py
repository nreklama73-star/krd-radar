import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category

# Публичные ленты (резервный режим, пока не подключена сессия живых чатов)
PUBLIC_CHANNELS = [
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

# Живые чаты и группы для чтения через Telegram API (Telethon)
LIVE_CHATS = [
    "krasnodar_chat",
    "reklama_krd_chat",
    "stroiteli_krd",
    "dizaynery_krasnodar",
    "chpu_chat",
    "naruzhka_chat",
    "sochi_chat_stroika"
]

MAX_AGE_HOURS = 48

def _run_web_fallback(seen):
    found = []
    now = datetime.now(timezone.utc)
    tg_host = ".".join(["t", "me"])
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    }

    for channel in PUBLIC_CHANNELS:
        url = f"https://{tg_host}/s/{channel}"
        try:
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"[Разведчик 1 - TG Web] Пропуск @{channel}: {e}")
            continue

        messages = html.split('class="tgme_widget_message_wrap')
        for block in messages[1:]:
            post_match = re.search(r'data-post="([^"]+)"', block)
            dt_match = re.search(r'datetime="([^"]+)"', block)
            text_match = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.S)

            if not post_match or not text_match:
                continue

            post_id = post_match.group(1)
            link = f"https://{tg_host}/{post_id}"
            if link in seen:
                continue

            if dt_match:
                try:
                    post_dt = datetime.fromisoformat(dt_match.group(1).replace("Z", "+00:00"))
                    if now - post_dt > timedelta(hours=MAX_AGE_HOURS):
                        continue
                except Exception:
                    pass

            text = clean_text(text_match.group(1))
            if is_relevant(text):
                seen.add(link)
                cat = detect_category(text)
                found.append((f"{cat}\n📍 Источник: Telegram (@{channel})", link, text[:500]))

        time.sleep(0.3)

    print(f"[Разведчик 1 - TG Web] Проверено каналов: {len(PUBLIC_CHANNELS)}, найдено: {len(found)}")
    return found

def run_tg_scout(seen):
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = os.environ.get("TG_SESSION") or ""

    if not (api_id and api_hash and session_str):
        print("[Разведчик 1 - TG] TG_SESSION не задана — работаю в веб-режиме по открытым каналам.")
        return _run_web_fallback(seen)

    try:
        from telethon.sync import TelegramClient
        from telethon.sessions import StringSession
    except ImportError:
        print("[Разведчик 1 - TG] Библиотека telethon не установлена — переключаюсь на веб-режим.")
        return _run_web_fallback(seen)

    found = []
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    tg_host = ".".join(["t", "me"])

    try:
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for chat in LIVE_CHATS:
                try:
                    for msg in client.iter_messages(chat, limit=60):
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
                            found.append((f"{cat}\n📍 Источник: Чат @{chat}{sender_info}", link, cleaned[:500]))
                except Exception as e:
                    print(f"[Разведчик 1 - TG API] Ошибка чтения чата @{chat}: {e}")
                    continue
    except Exception as e:
        print(f"[Разведчик 1 - TG API] Ошибка сессии Telethon: {e}")
        return _run_web_fallback(seen)

    print(f"[Разведчик 1 - TG API] Проверено живых чатов: {len(LIVE_CHATS)}, найдено: {len(found)}")
    return found
