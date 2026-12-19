import os
import re
import asyncio
import urllib.parse
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from telethon.tl.functions.messages import SearchGlobalRequest
from telethon.tl.types import InputMessagesFilterEmpty
from analyzer import (
    is_relevant,
    detect_category,
    clean_text,
    get_text_fingerprint,
    is_safe_for_auto_reply,
    get_clean_pitch,
    select_portfolio_photos,
)
from messenger_sender import auto_deliver_kp_external, normalize_ru_phone

DEFAULT_CHATS = [
    "stroitelstvo_krasnodar", "dizain_otdelka_krd", "work_stroika_krd",
    "stroikavkrasnodaree", "vsem_podryad", "krasnodar_reklama", "reklama_krd",
    "stroika_krd", "remont_krd_chat", "design_krd", "horeca_krd",
    "restoratory_krd", "mebel_krd", "mebelshiki_krd", "freelance_krd",
    "uslugi_krasnodar", "krd_rabota_uslugi"
]

GLOBAL_TG_QUERIES = [
    "фрезеровка краснодар",
    "раскрой акп краснодар",
    "фасадные кассеты краснодар",
    "3d фасад краснодар",
    "вентфасад краснодар",
    "вывеска заказать краснодар",
    "акриловый камень краснодар",
    "посуда для ресторана оптом",
    "доски для стейков заказать",
]

BLOCKED_CHAT_MARKERS = ("msk", "moskva", "moscow", "spb", "piter", "krasnoyarsk")
PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')

MAX_AUTO_DMS_PER_RUN = 4


def _load_chats():
    chats = list(DEFAULT_CHATS)
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            for line in f:
                val = line.strip().replace("https://t.me/", "").replace("@", "")
                if val and val not in chats and not any(b in val.lower() for b in BLOCKED_CHAT_MARKERS):
                    chats.append(val)
    return chats


def _build_action_links(text: str, username: str, pitch: str) -> str:
    links = []
    phones = PHONE_RE.findall(text)
    encoded_pitch = urllib.parse.quote(pitch[:900])

    if phones:
        p_norm = normalize_ru_phone(phones[0])
        if p_norm:
            links.append(f"💬 <a href=\"https://wa.me/{p_norm}?text={encoded_pitch}\">Отправить КП в WhatsApp</a>")
            links.append(f"🟦 <a href=\"https://max.ru/\">Открыть MAX (тел: +{p_norm})</a>")

    if username:
        links.append(f"✈️ <a href=\"https://t.me/{username}?text={encoded_pitch}\">Открыть ЛС Telegram (@{username})</a>")

    return ("\n" + " | ".join(links)) if links else ""


async def _send_visual_pitch_tg(client, target_entity, pitch: str, photos: list, reply_to_id=None):
    """Отправляет солидное КП с прикреплёнными фотографиями наших работ."""
    if photos:
        if len(pitch) <= 1000:
            await client.send_file(target_entity, photos, caption=pitch, reply_to=reply_to_id)
        else:
            await client.send_file(target_entity, photos, caption="📸 Образцы выполненных работ производственного бюро DEKOR-23 (Краснодар)", reply_to=reply_to_id)
            await asyncio.sleep(0.6)
            await client.send_message(target_entity, pitch, reply_to=reply_to_id)
    else:
        await client.send_message(target_entity, pitch, reply_to=reply_to_id)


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

    async def _process_message(msg, chat_uname: str, entity, source_label: str):
        nonlocal auto_replies
        text = clean_text(msg.message)
        fp = get_text_fingerprint(text)
        if fp and fp in seen:
            return
        if not is_relevant(text):
            return
        if fp:
            seen.add(fp)

        cat = detect_category(text)
        sender = None
        username = ""
        try:
            sender = await msg.get_sender()
            username = getattr(sender, "username", "") or ""
        except Exception:
            pass

        pitch = get_clean_pitch(text)
        photos = select_portfolio_photos(text)
        phones = PHONE_RE.findall(text)

        delivery_notes = []

        # 1. Автоотправка в Telegram (в ЛС с фото, либо ответом в чат если ник скрыт)
        if is_safe_for_auto_reply(text) and auto_replies < MAX_AUTO_DMS_PER_RUN:
            try:
                if username and sender:
                    await _send_visual_pitch_tg(client, sender, pitch, photos)
                    auto_replies += 1
                    photo_tag = f" + {len(photos)} фото" if photos else ""
                    delivery_notes.append(f"✅ Авто-КП{photo_tag} отправлено в ЛС @{username}")
                elif entity:
                    await _send_visual_pitch_tg(client, entity, pitch, photos, reply_to_id=msg.id)
                    auto_replies += 1
                    delivery_notes.append("✅ Авто-КП отправлено ответом под постом в чате")
            except Exception as send_err:
                print(f"[Разведчик 1 - TG] Не удалось автоотправить КП: {send_err}")

        # 2. Фоновая автоотправка в MAX / WhatsApp, если найден телефон и подключён шлюз GREEN-API
        if phones:
            ext_sent = auto_deliver_kp_external(phones[0], pitch, photos)
            for ch_name in ext_sent:
                delivery_notes.append(f"✅ Авто-КП отправлено в {ch_name}")

        link = f"https://t.me/{chat_uname}/{msg.id}" if chat_uname else source_label
        author_info = f" | Автор: @{username}" if username else ""
        action_links = _build_action_links(text, username, pitch)
        status_block = ("\n" + "\n".join(delivery_notes)) if delivery_notes else ""

        leads.append(
            f"{cat}\n📍 {source_label}\n🔗 {link}{author_info}\n\n{text[:650]}{status_block}{action_links}"
        )

    # Этап А: Скан чатов
    for chat in chats[:45]:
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
                await _process_message(msg, chat, entity, f"Чат @{chat}")
            await asyncio.sleep(0.35)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Остановка сессии Telethon (AuthKeyDuplicatedError).")
            return leads
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 12))
        except Exception:
            continue

    # Этап Б: Глобальный поиск по всему открытому Telegram
    for gq in GLOBAL_TG_QUERIES:
        try:
            res = await client(SearchGlobalRequest(
                q=gq,
                filter=InputMessagesFilterEmpty(),
                min_date=None,
                max_date=None,
                offset_rate=0,
                offset_peer=await client.get_input_entity("me"),
                offset_id=0,
                limit=20
            ))
            chats_map = {c.id: c for c in getattr(res, "chats", [])}
            for msg in getattr(res, "messages", []):
                if not getattr(msg, "message", None):
                    continue
                read_msgs += 1
                peer_id = getattr(getattr(msg, "peer_id", None), "channel_id", None) or getattr(getattr(msg, "peer_id", None), "chat_id", None)
                chat_obj = chats_map.get(peer_id)
                chat_uname = getattr(chat_obj, "username", "") or ""
                if chat_uname and any(b in chat_uname.lower() for b in BLOCKED_CHAT_MARKERS):
                    continue
                uid = f"tg_glob_{peer_id}_{msg.id}"
                if uid in seen:
                    continue
                seen.add(uid)
                await _process_message(msg, chat_uname, chat_obj, f"Глобальный поиск TG («{gq}»)")
            await asyncio.sleep(0.5)
        except Exception:
            continue

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов: {auto_replies}")
    return leads
