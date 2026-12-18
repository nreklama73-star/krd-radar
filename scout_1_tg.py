import os
import asyncio
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint, is_safe_for_auto_reply, get_clean_pitch

DEFAULT_CHATS = [
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "remont_krd_chat",
    "design_krd", "horeca_krd", "restoratory_krd", "mebel_krd",
    "freelance_krd", "uslugi_krasnodar", "krd_rabota_uslugi"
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
        async for dialog in client.iter_dialogs(limit=40):
            if dialog.is_group or dialog.is_channel:
                uname = getattr(dialog.entity, "username", None)
                if uname and uname not in chats:
                    chats.append(uname)
    except AuthKeyDuplicatedError:
        print("[Разведчик 1 - TG] Остановка: AuthKeyDuplicatedError.")
        return leads
    except Exception as e:
        print(f"[Разведчик 1 - TG] Не удалось прочитать список диалогов: {e}")

    for chat in chats[:35]:
        try:
            entity = await client.get_entity(chat)
            checked_chats += 1
            async for msg in client.iter_messages(entity, limit=25):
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
                    try:
                        sender = await msg.get_sender()
                        if sender and getattr(sender, "username", None):
                            sender_tag = f" | Автор: @{sender.username}"
                    except Exception:
                        pass

                    link = f"https://t.me/{chat}/{msg.id}"
                    reply_status = ""
                    if is_safe_for_auto_reply(text):
                        try:
                            pitch = get_clean_pitch(text)
                            await client.send_message(entity, pitch, reply_to=msg.id)
                            auto_replies += 1
                            reply_status = "\n✅ Отправлен автоответ в чат"
                        except Exception:
                            reply_status = ""

                    leads.append(f"{cat}\nИсточник: {link}{sender_tag}\n\n{text[:700]}{reply_status}")
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Остановка сессии Telethon (AuthKeyDuplicatedError).")
            break
        except FloodWaitError as fw:
            print(f"[Разведчик 1 - TG] FloodWait {fw.seconds}с — пауза.")
            await asyncio.sleep(min(fw.seconds, 15))
        except Exception:
            continue

    print(f"[Разведчик 1 - TG] Площадок: {checked_chats} | Прочитано сообщений: {read_msgs} | Найдено: {len(leads)} | Автоответов: {auto_replies}")
    return leads
