import os
import re
import asyncio
import urllib.parse
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from telethon.tl.functions.messages import SearchGlobalRequest
from telethon.tl.types import InputPeerEmpty
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint, is_safe_for_auto_reply, get_clean_pitch

DEFAULT_CHATS = [
    "stroitelstvo_krasnodar", "dizain_otdelka_krd", "work_stroika_krd",
    "stroikavkrasnodaree", "vsem_podryad", "mebelshiki_krd",
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "remont_krd_chat",
    "design_krd", "horeca_krd", "restoratory_krd", "uslugi_krasnodar",
    "krd_rabota_uslugi", "stroika_kras"
]

GLOBAL_QUERIES = [
    "фрезеровка краснодар", "раскрой акп краснодар", "фрезеровка композита краснодар",
    "фасадные кассеты краснодар", "вывеска заказать краснодар", "чпу резка краснодар",
    "акриловый камень краснодар", "посуда для ресторана оптом", "доски для стейков заказать"
]

BLOCKED_CHAT_MARKERS = ("msk", "moskva", "москв", "spb", "piter", "питер", "ekb", "nsk")
PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')

def _make_wa_link(phone_raw: str, pitch: str) -> str:
    digits = re.sub(r'\D', '', phone_raw)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    if len(digits) != 11:
        return ""
    encoded = urllib.parse.quote(pitch)
    return f"https://wa.me/{digits}?text={encoded}"

def _is_blocked_chat(chat_name: str, title: str = "") -> bool:
    combined = f"{chat_name} {title}".lower()
    return any(m in combined for m in BLOCKED_CHAT_MARKERS)

def _load_chats():
    chats = list(DEFAULT_CHATS)
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            for line in f:
                val = line.strip().replace("https://t.me/", "").replace("@", "")
                if val and val not in chats and not _is_blocked_chat(val):
                    chats.append(val)
    return chats

async def run_tg_scout(seen: set, client=None) -> list:
    leads = []
    if client is None:
        print("[Разведчик 1 - TG] Пропуск: нет активного клиента Telethon.")
        return leads

    chats = _load_chats()
    checked_chats = 0
    read_msgs = 0
    auto_replies = 0

    try:
        async for dialog in client.iter_dialogs(limit=50):
            if dialog.is_group or dialog.is_channel:
                uname = getattr(dialog.entity, "username", None)
                title = getattr(dialog.entity, "title", "")
                if uname and uname not in chats and not _is_blocked_chat(uname, title):
                    chats.append(uname)
    except AuthKeyDuplicatedError:
        print("[Разведчик 1 - TG] Остановка: AuthKeyDuplicatedError.")
        return leads
    except Exception as e:
        print(f"[Разведчик 1 - TG] Не удалось прочитать список диалогов: {e}")

    for chat in chats[:45]:
        if _is_blocked_chat(chat):
            continue
        try:
            entity = await client.get_entity(chat)
            title = getattr(entity, "title", "")
            if _is_blocked_chat(chat, title):
                continue
            checked_chats += 1
            async for msg in client.iter_messages(entity, limit=35):
                if not msg or not msg.message:
                    continue
                read_msgs += 1
                uid = f"tg_{chat}_{msg.id}"
                if uid in seen:
                    continue
                seen.add(uid)

                text = clean_text(msg.message)
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    continue

                if is_relevant(text):
                    if fp:
                        seen.add(fp)
                    cat = detect_category(text)
                    pitch = get_clean_pitch(text)
                    sender = None
                    sender_uname = None
                    try:
                        sender = await msg.get_sender()
                        sender_uname = getattr(sender, "username", None)
                    except Exception:
                        pass

                    link = f"https://t.me/{chat}/{msg.id}"
                    actions = []

                    phones = PHONE_RE.findall(text)
                    if phones:
                        wa_url = _make_wa_link(phones[0], pitch)
                        if wa_url:
                            actions.append(f"💬 Отправить КП в WhatsApp: {wa_url}")

                    if is_safe_for_auto_reply(text) and auto_replies < 3:
                        if sender_uname and sender:
                            try:
                                await client.send_message(sender, pitch)
                                auto_replies += 1
                                actions.append(f"✅ Отправлено личное КП в TG (@{sender_uname})")
                            except Exception:
                                pass
                        else:
                            try:
                                await client.send_message(entity, pitch, reply_to=msg.id)
                                auto_replies += 1
                                actions.append("✅ Отправлен ответ-КП под постом в чате")
                            except Exception:
                                pass

                    sender_tag = f" | Автор: @{sender_uname}" if sender_uname else ""
                    action_block = ("\n" + "\n".join(actions)) if actions else ""
                    leads.append(f"{cat}\n📍 Площадка: https://t.me/{chat}\n🔗 Сообщение: {link}{sender_tag}\n\n{text[:650]}{action_block}")
            await asyncio.sleep(0.35)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Остановка сессии Telethon (AuthKeyDuplicatedError).")
            return leads
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 12))
        except Exception:
            continue

    for gq in GLOBAL_QUERIES[:6]:
        try:
            res = await client(SearchGlobalRequest(
                q=gq,
                filter=InputPeerEmpty(),
                min_date=None,
                max_date=None,
                offset_rate=0,
                offset_peer=InputPeerEmpty(),
                offset_id=0,
                limit=15
            ))
            chats_map = {c.id: c for c in getattr(res, "chats", [])}
            users_map = {u.id: u for u in getattr(res, "users", [])}
            for msg in getattr(res, "messages", []):
                if not getattr(msg, "message", None):
                    continue
                read_msgs += 1
                peer_id = getattr(msg.peer_id, "channel_id", None) or getattr(msg.peer_id, "chat_id", None)
                chat_obj = chats_map.get(peer_id)
                uname = getattr(chat_obj, "username", None)
                title = getattr(chat_obj, "title", "")
                if not uname or _is_blocked_chat(uname, title):
                    continue
                uid = f"tg_glob_{uname}_{msg.id}"
                if uid in seen:
                    continue
                seen.add(uid)
                text = clean_text(msg.message)
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    continue
                if is_relevant(text):
                    if fp:
                        seen.add(fp)
                    cat = detect_category(text)
                    pitch = get_clean_pitch(text)
                    from_id = getattr(getattr(msg, "from_id", None), "user_id", None)
                    sender = users_map.get(from_id)
                    sender_uname = getattr(sender, "username", None)
                    link = f"https://t.me/{uname}/{msg.id}"
                    actions = []
                    phones = PHONE_RE.findall(text)
                    if phones:
                        wa_url = _make_wa_link(phones[0], pitch)
                        if wa_url:
                            actions.append(f"💬 Отправить КП в WhatsApp: {wa_url}")
                    if is_safe_for_auto_reply(text) and auto_replies < 3 and sender_uname and sender:
                        try:
                            await client.send_message(sender, pitch)
                            auto_replies += 1
                            actions.append(f"✅ Отправлено личное КП в TG (@{sender_uname})")
                        except Exception:
                            pass
                    sender_tag = f" | Автор: @{sender_uname}" if sender_uname else ""
                    action_block = ("\n" + "\n".join(actions)) if actions else ""
                    leads.append(f"{cat}\n🔎 Глобальный поиск TG («{gq}»)\n🔗 {link}{sender_tag}\n\n{text[:650]}{action_block}")
            await asyncio.sleep(0.5)
        except Exception:
            continue

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов: {auto_replies}")
    return leads
