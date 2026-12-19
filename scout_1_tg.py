import os
import re
import asyncio
import urllib.parse
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint, is_safe_for_auto_reply, get_clean_pitch

DEFAULT_CHATS = [
    "stroitelstvo_krasnodar", "dizain_otdelka_krd", "work_stroika_krd",
    "stroikavkrasnodaree", "vsem_podryad", "mebelshiki_krd",
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "remont_krd_chat",
    "design_krd", "horeca_krd", "restoratory_krd",
    "freelance_krd", "uslugi_krasnodar", "krd_rabota_uslugi"
]

GLOBAL_TG_QUERIES = [
    "фрезеровка краснодар", "раскрой акп краснодар", "фрезеровка композита краснодар",
    "фасадные кассеты краснодар", "вентфасад краснодар", "вывеска заказать краснодар",
    "акриловый камень краснодар", "посуда для ресторана оптом", "доски для стейков заказать"
]

BLOCKED_CHAT_MARKERS = ("msk", "москв", "spb", "питер", "санкт")
PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')

def _normalize_phone(raw_phone: str) -> str:
    digits = re.sub(r'\D', '', raw_phone)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    return digits

def _build_contact_links(phone_digits: str, username: str, pitch_text: str) -> str:
    enc = urllib.parse.quote(pitch_text)
    links = []
    if phone_digits:
        links.append(f"💬 WhatsApp: https://wa.me/{phone_digits}?text={enc}")
        links.append(f"🟦 MAX: https://max.ru/u/{phone_digits}")
    if username:
        uname = username.lstrip("@")
        links.append(f"✈️ Telegram: https://t.me/{uname}?text={enc}")
    if links:
        return "\n" + "\n".join(links) + f"\n📋 Текст КП для вставки:\n{pitch_text}"
    return ""

def _load_chats():
    chats = list(DEFAULT_CHATS)
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            for line in f:
                val = line.strip().replace("https://t.me/", "").replace("@", "")
                if val and val not in chats and not any(b in val.lower() for b in BLOCKED_CHAT_MARKERS):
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
                if uname and uname not in chats and not any(b in uname.lower() for b in BLOCKED_CHAT_MARKERS):
                    chats.append(uname)
    except AuthKeyDuplicatedError:
        print("[Разведчик 1 - TG] Остановка: AuthKeyDuplicatedError.")
        return leads
    except Exception as e:
        print(f"[Разведчик 1 - TG] Не удалось прочитать список диалогов: {e}")

    for chat in chats[:40]:
        if any(b in chat.lower() for b in BLOCKED_CHAT_MARKERS):
            continue
        try:
            entity = await client.get_entity(chat)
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
                    sender_uname = ""
                    sender_phone = ""
                    try:
                        sender = await msg.get_sender()
                        if sender:
                            sender_uname = getattr(sender, "username", "") or ""
                            raw_p = getattr(sender, "phone", "") or ""
                            if raw_p:
                                sender_phone = _normalize_phone(raw_p)
                    except Exception:
                        pass

                    if not sender_phone:
                        m_phone = PHONE_RE.search(text)
                        if m_phone:
                            sender_phone = _normalize_phone(m_phone.group(0))

                    sender_tag = f" | Автор: @{sender_uname}" if sender_uname else ""
                    link = f"https://t.me/{chat}/{msg.id}"
                    pitch = get_clean_pitch(text)
                    reply_status = ""

                    if is_safe_for_auto_reply(text) and auto_replies < 3:
                        try:
                            if sender_uname:
                                await client.send_message(sender_uname, pitch)
                                auto_replies += 1
                                reply_status = f"\n✅ Автоматически отправлено КП в ЛС @{sender_uname}"
                            else:
                                await client.send_message(entity, pitch, reply_to=msg.id)
                                auto_replies += 1
                                reply_status = "\n✅ Автоматически оставлен ответ с КП под постом в чате"
                        except Exception:
                            reply_status = ""

                    contact_block = _build_contact_links(sender_phone, sender_uname, pitch)
                    leads.append(f"{cat}\n📍 Площадка: https://t.me/{chat}\n🔗 Сообщение: {link}{sender_tag}\n\n{text[:650]}{reply_status}{contact_block}")
            await asyncio.sleep(0.35)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Остановка сессии Telethon (AuthKeyDuplicatedError).")
            break
        except FloodWaitError as fw:
            print(f"[Разведчик 1 - TG] FloodWait {fw.seconds}с — пауза.")
            await asyncio.sleep(min(fw.seconds, 15))
        except Exception:
            continue

    for gq in GLOBAL_TG_QUERIES:
        try:
            async for msg in client.iter_messages(None, search=gq, limit=15):
                if not msg or not msg.message:
                    continue
                read_msgs += 1
                chat_obj = getattr(msg, "chat", None)
                c_uname = getattr(chat_obj, "username", "") or ""
                if c_uname and any(b in c_uname.lower() for b in BLOCKED_CHAT_MARKERS):
                    continue
                uid = f"tg_glob_{c_uname or msg.chat_id}_{msg.id}"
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
                    sender_uname = ""
                    sender_phone = ""
                    try:
                        sender = await msg.get_sender()
                        if sender:
                            sender_uname = getattr(sender, "username", "") or ""
                            raw_p = getattr(sender, "phone", "") or ""
                            if raw_p:
                                sender_phone = _normalize_phone(raw_p)
                    except Exception:
                        pass

                    if not sender_phone:
                        m_phone = PHONE_RE.search(text)
                        if m_phone:
                            sender_phone = _normalize_phone(m_phone.group(0))

                    sender_tag = f" | Автор: @{sender_uname}" if sender_uname else ""
                    link = f"https://t.me/{c_uname}/{msg.id}" if c_uname else f"Глобальный поиск («{gq}»)"
                    pitch = get_clean_pitch(text)
                    reply_status = ""

                    if is_safe_for_auto_reply(text) and sender_uname and auto_replies < 3:
                        try:
                            await client.send_message(sender_uname, pitch)
                            auto_replies += 1
                            reply_status = f"\n✅ Автоматически отправлено КП в ЛС @{sender_uname}"
                        except Exception:
                            reply_status = ""

                    contact_block = _build_contact_links(sender_phone, sender_uname, pitch)
                    leads.append(f"{cat}\n🔎 Глобальный поиск TG («{gq}»)\n🔗 {link}{sender_tag}\n\n{text[:650]}{reply_status}{contact_block}")
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            break
        except Exception:
            continue

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов в ЛС: {auto_replies}")
    return leads
