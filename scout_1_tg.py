import os
import asyncio
from telethon import functions
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint, is_safe_for_auto_reply, get_clean_pitch

SEED_CHATS = [
    "stroitelstvo_krasnodar", "stroitely_krasnodara", "dizain_otdelka_krd",
    "stroikavkrasnodaree", "work_stroika_krd", "vsem_podryad",
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "remont_krd_chat",
    "design_krd", "horeca_krd", "restoratory_krd",
    "freelance_krd", "uslugi_krasnodar", "krd_rabota_uslugi",
    "zakazy_reklama", "reklama_zakaz_chat", "stroyka_zakazy_krd",
    "krasnodar_obyavleniya", "baraholka_krasnodar_chat", "krd_uslugi_chat",
    "sochi_uslugi_chat", "novorossiysk_uslugi", "anapa_uslugi_chat",
    "krasnodar_stroy_chat", "otdelka_krasnodar_chat", "arhitektory_krd"
]

DISCOVER_CHAT_QUERIES = [
    "реклама краснодар", "стройка краснодар", "отделка краснодар",
    "дизайн краснодар", "ремонт краснодар", "строители краснодар",
    "заказы реклама", "horeca краснодар", "услуги краснодар", "субподряд"
]

GLOBAL_SEARCH_QUERIES = [
    "фрезеровка краснодар",
    "раскрой краснодар",
    "фрезеровка акп",
    "фрезеровка композита",
    "фасадные кассеты",
    "вентфасад краснодар",
    "входная группа краснодар",
    "вывеску краснодар",
    "вывеска краснодар",
    "объемные буквы краснодар",
    "лазерная резка краснодар",
    "резка фанеры краснодар",
    "резка пвх краснодар",
    "резка акрила краснодар",
    "искусственный камень краснодар",
    "подоконник камень краснодар",
    "посуда для ресторана",
    "доски для подачи",
    "доски для стейков",
    "менажницы оптом",
    "шашлычный поднос"
]

def _load_chats():
    chats = list(SEED_CHATS)
    if os.path.exists("discovered_sources.txt"):
        with open("discovered_sources.txt", "r", encoding="utf-8") as f:
            for line in f:
                val = line.strip().replace("https://t.me/", "").replace("@", "")
                if val and val not in chats:
                    chats.append(val)
    return chats

def _save_discovered(chats):
    with open("discovered_sources.txt", "w", encoding="utf-8") as f:
        for c in sorted(set(chats))[:300]:
            f.write(c + "\n")

async def _discover_new_chats(client, chats):
    added = 0
    for q in DISCOVER_CHAT_QUERIES[:5]:
        try:
            res = await client(functions.contacts.SearchRequest(q=q, limit=15))
            for ch in getattr(res, "chats", []):
                uname = getattr(ch, "username", None)
                if uname and uname not in chats:
                    chats.append(uname)
                    added += 1
            await asyncio.sleep(0.4)
        except Exception:
            continue
    if added > 0:
        _save_discovered(chats)
    return added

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
        async for dialog in client.iter_dialogs(limit=60):
            if dialog.is_group or dialog.is_channel:
                uname = getattr(dialog.entity, "username", None)
                if uname and uname not in chats:
                    chats.append(uname)
    except AuthKeyDuplicatedError:
        print("[Разведчик 1 - TG] Остановка: AuthKeyDuplicatedError.")
        return leads
    except Exception as e:
        print(f"[Разведчик 1 - TG] Не удалось прочитать список диалогов: {e}")

    new_found = await _discover_new_chats(client, chats)
    if new_found:
        print(f"[Разведчик 1 - TG] Найдено новых площадок в поиске: +{new_found}")

    for chat in chats[:60]:
        try:
            entity = await client.get_entity(chat)
            checked_chats += 1
            async for msg in client.iter_messages(entity, limit=40):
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
                    sender_tag = ""
                    sender = None
                    try:
                        sender = await msg.get_sender()
                        if sender and getattr(sender, "username", None):
                            sender_tag = f" | Автор: @{sender.username}"
                    except Exception:
                        pass

                    link = f"https://t.me/{chat}/{msg.id}"
                    reply_status = ""
                    if auto_replies < 3 and sender and getattr(sender, "username", None) and not getattr(sender, "bot", False) and is_safe_for_auto_reply(text):
                        try:
                            pitch = get_clean_pitch(text)
                            await client.send_message(sender, pitch)
                            auto_replies += 1
                            reply_status = f"\n✅ Отправлено личное КП клиенту @{sender.username}"
                        except Exception:
                            reply_status = ""

                    leads.append(f"{cat}\n📍 Площадка: https://t.me/{chat}\n🔗 Сообщение: {link}{sender_tag}\n\n{text[:700]}{reply_status}")
            await asyncio.sleep(0.35)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Остановка сессии Telethon (AuthKeyDuplicatedError).")
            return leads
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 10))
        except Exception:
            continue

    for kw in GLOBAL_SEARCH_QUERIES:
        try:
            async for msg in client.iter_messages(None, search=kw, limit=25):
                if not msg or not msg.message:
                    continue
                read_msgs += 1
                chat_obj = msg.chat
                chat_uname = getattr(chat_obj, "username", None) or str(getattr(msg, "chat_id", "global"))
                if getattr(chat_obj, "username", None) and chat_obj.username not in chats:
                    chats.append(chat_obj.username)
                    _save_discovered(chats)

                uid = f"tg_glob_{chat_uname}_{msg.id}"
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
                    sender_tag = ""
                    sender = None
                    try:
                        sender = await msg.get_sender()
                        if sender and getattr(sender, "username", None):
                            sender_tag = f" | Автор: @{sender.username}"
                    except Exception:
                        pass

                    link = f"https://t.me/{chat_uname}/{msg.id}" if getattr(chat_obj, "username", None) else f"Поиск TG: «{kw}»"
                    reply_status = ""
                    if auto_replies < 3 and sender and getattr(sender, "username", None) and not getattr(sender, "bot", False) and is_safe_for_auto_reply(text):
                        try:
                            pitch = get_clean_pitch(text)
                            await client.send_message(sender, pitch)
                            auto_replies += 1
                            reply_status = f"\n✅ Отправлено личное КП клиенту @{sender.username}"
                        except Exception:
                            reply_status = ""

                    leads.append(f"{cat}\n🔎 Глобальный поиск TG («{kw}»)\n🔗 {link}{sender_tag}\n\n{text[:700]}{reply_status}")
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 10))
        except Exception:
            continue

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов в ЛС: {auto_replies}")
    return leads
