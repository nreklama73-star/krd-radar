import os
import random
import asyncio
from datetime import datetime, timedelta, timezone
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from telethon.tl.types import User
from telethon.tl.functions.contacts import SearchRequest
from analyzer import (
    is_relevant,
    detect_category,
    clean_text,
    get_text_fingerprint,
    is_safe_for_auto_reply,
    get_clean_pitch,
    load_history,
    save_history,
)

MAX_AGE_HOURS = 96
AUTO_DM_ENABLED = True
MAX_AUTO_DM_PER_RUN = 3
REPLIED_USERS_FILE = "replied_users.txt"

DEFAULT_CHATS = [
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "remont_krd_chat",
    "design_krd", "horeca_krd", "restoratory_krd", "mebel_krd",
    "freelance_krd", "uslugi_krasnodar", "krd_rabota_uslugi",
    "stroiteli_krasnodar", "reklama_yug", "stroika_kuban", "sochi_reklama"
]

GLOBAL_TG_QUERIES = [
    "фрезеровка краснодар",
    "раскрой краснодар",
    "раскрой фанеры краснодар",
    "фрезеровка акп",
    "фрезеровка композита",
    "фасадные кассеты",
    "вывеска краснодар",
    "объемные буквы краснодар",
    "резка акрила краснодар",
    "чпу краснодар",
    "ищу фрезеровку",
    "посуда для ресторана",
    "доски для стейков",
    "менажницы оптом",
    "шашлычный поднос"
]

DISCOVERY_TERMS = [
    "реклама краснодар",
    "стройка краснодар",
    "мебельщики краснодар",
    "дизайнеры краснодар",
    "рестораторы краснодар",
    "услуги краснодар"
]

def _load_chats():
    chats = list(DEFAULT_CHATS)
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            for line in f:
                val = line.strip().replace("https://t.me/", "").replace("@", "")
                if val and val not in chats:
                    chats.append(val)
    return chats

def _save_discovered_chat(username: str):
    if not username:
        return
    existing = set()
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            existing = set(line.strip() for line in f if line.strip())
    if username not in existing:
        with open("discovered_sources.txt", "a", encoding="utf-8") as f:
            f.write(username + "\n")

async def run_tg_scout(seen: set, client=None) -> list:
    leads = []
    if client is None:
        print("[Разведчик 1 - TG] Пропуск: нет активного клиента Telethon.")
        return leads

    replied_users = load_history(REPLIED_USERS_FILE)
    auto_dm_count = 0
    min_dt = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    checked_chats = 0
    read_msgs = 0
    checked_ids = set()

    try:
        me = await client.get_me()
        me_id = getattr(me, "id", None)
    except AuthKeyDuplicatedError:
        print("[Разведчик 1 - TG] Остановка: AuthKeyDuplicatedError.")
        return leads
    except Exception:
        me_id = None

    async def process_msg(msg, source_label: str, entity=None, chat_uname: str = None):
        nonlocal auto_dm_count, read_msgs
        if not msg or not getattr(msg, "message", None):
            return
        msg_date = getattr(msg, "date", None)
        if msg_date and msg_date < min_dt:
            return
        if isinstance(entity, User) or getattr(entity, "bot", False):
            return

        sender = None
        try:
            sender = await msg.get_sender()
        except Exception:
            sender = getattr(msg, "sender", None)

        if sender and getattr(sender, "bot", False):
            return
        if me_id and sender and getattr(sender, "id", None) == me_id:
            return

        read_msgs += 1
        ent_id = getattr(entity, "id", source_label)
        uid = f"tg_{chat_uname or ent_id}_{msg.id}"
        if uid in seen:
            return
        seen.add(uid)

        raw_text = clean_text(msg.message)
        fp = get_text_fingerprint(raw_text)
        if fp and fp in seen:
            return

        context_text = f"[Источник: {source_label}] {raw_text}"
        if is_relevant(context_text):
            if fp:
                seen.add(fp)
            cat = detect_category(context_text)
            is_person = isinstance(sender, User) and not getattr(sender, "bot", False)
            sender_id = str(sender.id) if is_person else ""
            sender_uname = getattr(sender, "username", None) if is_person else None
            sender_tag = f" | Автор: @{sender_uname}" if sender_uname else ""

            if chat_uname:
                link = f"https://t.me/{chat_uname}/{msg.id}"
            else:
                clean_cid = str(ent_id).replace("-100", "")
                link = f"https://t.me/c/{clean_cid}/{msg.id}"

            dm_status = ""
            if (
                AUTO_DM_ENABLED
                and auto_dm_count < MAX_AUTO_DM_PER_RUN
                and is_person
                and sender_id
                and sender_id not in replied_users
                and is_safe_for_auto_reply(context_text)
            ):
                try:
                    pitch = get_clean_pitch(context_text)
                    await client.send_message(sender, pitch)
                    replied_users.add(sender_id)
                    auto_dm_count += 1
                    dm_status = "\n✅ АВТОПИЛОТ: КП отправлено заказчику в личку"
                    await asyncio.sleep(random.uniform(8.0, 14.0))
                except Exception as dm_err:
                    dm_status = f"\n⚠️ Личка закрыта ({dm_err})"

            leads.append(f"{cat}{dm_status}\n📍 Площадка: {source_label}{sender_tag}\n🔗 {link}\n\n{raw_text[:650]}")

    # 1. Диалоги аккаунта
    try:
        async for dialog in client.iter_dialogs(limit=120):
            entity = dialog.entity
            if isinstance(entity, User) or getattr(entity, "bot", False):
                continue
            title = dialog.name or ""
            if any(bad in title.lower() for bad in ["чп краснодар", "новости", "сводк", "дтп", "афиша"]):
                continue
            if not (dialog.is_group or dialog.is_channel):
                continue
            if entity.id in checked_ids:
                continue
            checked_ids.add(entity.id)
            checked_chats += 1
            uname = getattr(entity, "username", None)
            try:
                async for msg in client.iter_messages(entity, limit=60):
                    if msg.date and msg.date < min_dt:
                        break
                    await process_msg(msg, title, entity, uname)
            except Exception:
                continue
    except AuthKeyDuplicatedError:
        print("[Разведчик 1 - TG] Остановка: AuthKeyDuplicatedError.")
        return leads
    except Exception as e:
        print(f"[Разведчик 1 - TG] Диалоги: {e}")

    # 2. Открытые чаты из списка и обнаруженных источников
    for chat_uname in _load_chats()[:30]:
        try:
            entity = await client.get_entity(chat_uname)
            if entity.id in checked_ids:
                continue
            checked_ids.add(entity.id)
            checked_chats += 1
            title = getattr(entity, "title", chat_uname)
            async for msg in client.iter_messages(entity, limit=40):
                if msg.date and msg.date < min_dt:
                    break
                await process_msg(msg, title, entity, chat_uname)
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 12))
        except Exception:
            continue

    # 3. Автопоиск новых открытых региональных групп
    for term in random.sample(DISCOVERY_TERMS, min(3, len(DISCOVERY_TERMS))):
        try:
            res = await client(SearchRequest(q=term, limit=10))
            for chat in getattr(res, "chats", []):
                if chat.id in checked_ids or not getattr(chat, "megagroup", False):
                    continue
                checked_ids.add(chat.id)
                checked_chats += 1
                c_title = getattr(chat, "title", term)
                c_uname = getattr(chat, "username", None)
                if c_uname:
                    _save_discovered_chat(c_uname)
                try:
                    async for msg in client.iter_messages(chat, limit=30):
                        if msg.date and msg.date < min_dt:
                            break
                        await process_msg(msg, f"Открытый чат: {c_title}", chat, c_uname)
                except Exception:
                    continue
            await asyncio.sleep(1.0)
        except Exception:
            continue

    # 4. Глобальный поиск по всему открытому Telegram
    for q in GLOBAL_TG_QUERIES:
        try:
            async for msg in client.iter_messages(None, search=q, limit=25):
                if msg.date and msg.date < min_dt:
                    break
                chat = getattr(msg, "chat", None)
                if not chat or isinstance(chat, User) or getattr(chat, "bot", False):
                    continue
                c_title = getattr(chat, "title", None) or getattr(chat, "username", "Поиск TG")
                c_uname = getattr(chat, "username", None)
                await process_msg(msg, f"Глобальный поиск ({c_title})", chat, c_uname)
            await asyncio.sleep(0.8)
        except AuthKeyDuplicatedError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 12))
        except Exception:
            continue

    if auto_dm_count > 0:
        save_history(replied_users, REPLIED_USERS_FILE)

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов в ЛС: {auto_dm_count}")
    return leads
