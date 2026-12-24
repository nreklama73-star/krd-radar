import os
import re
import random
import asyncio
import urllib.parse
from datetime import datetime, timezone, timedelta
from telethon.tl.functions.messages import SearchGlobalRequest
from telethon.tl.types import InputPeerEmpty
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint, is_safe_for_auto_reply, get_clean_pitch, select_portfolio_photos

DEFAULT_CHATS = [
    "stroitelstvo_krasnodar", "dizain_otdelka_krd", "work_stroika_krd",
    "stroikavkrasnodaree", "vsem_podryad", "mebelshiki_krd",
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "remont_krd_chat",
    "design_krd", "horeca_krd", "restoratory_krd", "uslugi_krasnodar"
]

GLOBAL_QUERIES = [
    "фрезеровка краснодар", "раскрой акп краснодар", "фасадные кассеты краснодар",
    "фрезеровка композита", "вывеска заказать краснодар", "объемные буквы краснодар",
    "акриловый камень краснодар", "посуда для ресторана", "доски для стейков",
    "открываем ресторан краснодар", "открываем кафе краснодар", "входная группа краснодар"
]

BLOCKED_CHAT_MARKERS = ("msk", "москва", "spb", "питер", "спб", "красноярск", "екб", "новосибирск")
PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')


def _load_chats():
    chats = list(DEFAULT_CHATS)
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            for line in f:
                val = line.strip().replace("https://t.me/", "").replace("@", "")
                if val and val not in chats:
                    chats.append(val)
    return chats


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r'\D', '', raw)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    return digits


def _build_action_links(text: str, sender_username: str, pitch: str) -> str:
    links = []
    phones = PHONE_RE.findall(text)
    if phones:
        wa_num = _normalize_phone(phones[0])
        if len(wa_num) == 11:
            wa_url = f"https://wa.me/{wa_num}?text={urllib.parse.quote(pitch)}"
            links.append(f'<a href="{wa_url}">💬 Открыть WhatsApp с готовым КП</a>')
    if sender_username:
        tg_url = f"https://t.me/{sender_username}"
        links.append(f'<a href="{tg_url}">✈️ Написать в Telegram (@{sender_username})</a>')
    return "\n".join(links)


async def _send_pitch_with_photos(client, target, pitch: str, context_text: str, reply_to=None):
    photos = select_portfolio_photos(context_text)
    if photos:
        try:
            await client.send_file(target, photos, caption=pitch[:1024], reply_to=reply_to)
            if len(pitch) > 1024:
                await asyncio.sleep(1.5)
                await client.send_message(target, pitch[1024:], reply_to=reply_to)
            return True
        except Exception:
            pass
    await client.send_message(target, pitch, reply_to=reply_to)
    return False


async def _process_tg_message(msg, chat_label: str, link: str, entity, seen: set, client, leads: list, auto_replies_state: list):
    text = clean_text(msg.message)
    fp = get_text_fingerprint(text)
    if fp and f"fp_{fp}" in seen:
        return

    if not is_relevant(text):
        return

    if fp:
        seen.add(f"fp_{fp}")
    cat = detect_category(text)
    sender_username = ""
    try:
        sender = await msg.get_sender()
        sender_username = getattr(sender, "username", "") or ""
    except Exception:
        pass

    phones = PHONE_RE.findall(text)
    norm_phones = [_normalize_phone(p) for p in phones if len(_normalize_phone(p)) == 11]

    if sender_username and (f"user_{sender_username.lower()}" in seen or f"tg_{sender_username.lower()}" in seen):
        return
    if any(f"ph_{p}" in seen for p in norm_phones):
        return

    if sender_username:
        seen.add(f"user_{sender_username.lower()}")
        seen.add(f"tg_{sender_username.lower()}")
    for p in norm_phones:
        seen.add(f"ph_{p}")

    pitch = get_clean_pitch(text)
    reply_status = ""

    if is_safe_for_auto_reply(text) and auto_replies_state[0] < 3:
        try:
            await asyncio.sleep(random.randint(15, 25))
            if sender_username:
                with_photos = await _send_pitch_with_photos(client, sender_username, pitch, text)
                auto_replies_state[0] += 1
                photo_tag = " + фото работ" if with_photos else ""
                reply_status = f"\n✅ Личное КП{photo_tag} отправлено @{sender_username}"
            elif entity is not None:
                with_photos = await _send_pitch_with_photos(client, entity, pitch, text, reply_to=msg.id)
                auto_replies_state[0] += 1
                photo_tag = " + фото работ" if with_photos else ""
                reply_status = f"\n✅ Ответ с КП{photo_tag} оставлен под постом в чате"
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 15))
        except Exception:
            pass

    action_links = _build_action_links(text, sender_username, pitch)
    safe_text = text[:600].replace("<", "&lt;").replace(">", "&gt;")
    safe_pitch = pitch.replace("<", "&lt;").replace(">", "&gt;")

    card = (
        f"<b>{cat}</b>\n"
        f"📍 Площадка: {link}\n\n"
        f"<b>Запрос клиента:</b>\n{safe_text}{reply_status}\n\n"
        f"{action_links}\n\n"
        f"📋 <b>Готовый текст КП (если нужно скопировать):</b>\n<code>{safe_pitch}</code>"
    )
    leads.append(card)


async def run_tg_scout(seen: set, client=None) -> list:
    leads = []
    if client is None:
        return leads

    chats = _load_chats()
    checked_chats = 0
    read_msgs = 0
    auto_replies_state = [0]

    try:
        async for dialog in client.iter_dialogs(limit=50):
            if dialog.is_group or dialog.is_channel:
                uname = getattr(dialog.entity, "username", None)
                if uname and not any(b in uname.lower() for b in BLOCKED_CHAT_MARKERS):
                    if uname not in chats:
                        chats.append(uname)
    except AuthKeyDuplicatedError:
        return leads
    except Exception:
        pass

    for chat in chats[:40]:
        if any(b in chat.lower() for b in BLOCKED_CHAT_MARKERS):
            continue
        try:
            entity = await client.get_entity(chat)
            checked_chats += 1
            async for msg in client.iter_messages(entity, limit=30):
                if not msg or not msg.message:
                    continue
                read_msgs += 1
                uid = f"tg_{chat}_{msg.id}"
                if uid in seen:
                    continue
                seen.add(uid)
                link = f"https://t.me/{chat}/{msg.id}"
                await _process_tg_message(msg, chat, link, entity, seen, client, leads, auto_replies_state)
            await asyncio.sleep(0.3)
        except AuthKeyDuplicatedError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 10))
        except Exception:
            continue

    cutoff = datetime.now(timezone.utc) - timedelta(days=5)
    for gq in GLOBAL_QUERIES:
        try:
            res = await client(SearchGlobalRequest(
                q=gq,
                filter=InputPeerEmpty(),
                min_date=cutoff,
                max_date=None,
                offset_rate=0,
                offset_peer=InputPeerEmpty(),
                offset_id=0,
                limit=15
            ))
            chats_map = {c.id: c for c in getattr(res, "chats", [])}
            for msg in getattr(res, "messages", []):
                if not getattr(msg, "message", None):
                    continue
                read_msgs += 1
                peer_chat_id = getattr(getattr(msg, "peer_id", None), "channel_id", None) or getattr(getattr(msg, "peer_id", None), "chat_id", None)
                chat_obj = chats_map.get(peer_chat_id)
                uname = getattr(chat_obj, "username", None) if chat_obj else None
                if uname and any(b in uname.lower() for b in BLOCKED_CHAT_MARKERS):
                    continue
                uid = f"tg_glob_{peer_chat_id}_{msg.id}"
                if uid in seen:
                    continue
                seen.add(uid)
                link = f"https://t.me/{uname}/{msg.id}" if uname else f"Глобальный поиск TG («{gq}»)"
                await _process_tg_message(msg, uname or "global", link, chat_obj, seen, client, leads, auto_replies_state)
            await asyncio.sleep(1.2)
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 10))
        except Exception:
            continue

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} + глобальный поиск | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов: {auto_replies_state[0]}")
    return leads
