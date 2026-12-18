import asyncio
from telethon.tl.functions.messages import SearchGlobalRequest
from telethon.tl.types import InputMessagesFilterEmpty
from telethon.errors import FloodWaitError, ChatWriteForbiddenError, UserBannedInChannelError, AuthKeyDuplicatedError
from analyzer import is_relevant_lead, generate_auto_reply, detect_category, clean_text, get_text_fingerprint

TG_CHANNELS = [
    "krd_reklama", "reklama_krasnodar", "krasnodar_reklama",
    "stroika_krd", "stroiteli_krasnodar", "remont_krd", "otdelka_krasnodar",
    "rabota_krasnodar", "podrabotka_krd", "uslugi_krasnodar",
    "baraholka_krd", "obyavleniya_krasnodar", "krd_chat", "krasnodar_chat",
    "mebel_krasnodar", "mebel_krd", "design_krd", "dizayn_krasnodar",
    "horeca_krd", "restoratory_krd", "obshchepit_krasnodar",
    "svarka_krd", "metalloobrabotka_krd", "fasady_krd", "cnc_russia", "chpu_rus"
]

TG_SEARCH_QUERIES = [
    "фрезеровка краснодар",
    "раскрой композита краснодар",
    "фасадные кассеты краснодар",
    "посуда для ресторана краснодар",
    "доски для подачи логотип",
    "мебель на заказ краснодар чпу",
    "резка фанеры краснодар",
    "акриловый камень фрезеровка",
    "изготовление вывесок краснодар",
    "подарки военнослужащим латунь",
]

AUTO_REPLY_ENABLED = True
MAX_AUTO_REPLIES_PER_RUN = 2


async def run_tg_scout(client, seen, replied_users, notify_callback=None):
    found = []
    auto_replies_sent = 0
    checked_messages = 0
    active_sources = 0

    for channel in TG_CHANNELS:
        try:
            entity = await client.get_entity(channel)
            active_sources += 1
            async for msg in client.iter_messages(entity, limit=25):
                if not msg or not msg.text:
                    continue
                checked_messages += 1

                msg_id = f"tg_{channel}_{msg.id}"
                if msg_id in seen:
                    continue

                text = clean_text(msg.text)
                txt_hash = get_text_fingerprint(text)
                if txt_hash and txt_hash in seen:
                    seen.add(msg_id)
                    continue

                seen.add(msg_id)
                if txt_hash:
                    seen.add(txt_hash)

                if not is_relevant_lead(text, source_name=f"TG @{channel}"):
                    continue

                link = f"https://t.me/{channel}/{msg.id}"
                category = detect_category(text)
                reply_status = ""

                if AUTO_REPLY_ENABLED and auto_replies_sent < MAX_AUTO_REPLIES_PER_RUN and msg.sender_id:
                    sender_key = f"tg_user_{msg.sender_id}"
                    if sender_key not in replied_users and msg.sender_id > 0:
                        reply_text = generate_auto_reply(text, category)
                        if reply_text:
                            try:
                                await client.send_message(msg.sender_id, reply_text)
                                replied_users.add(sender_key)
                                auto_replies_sent += 1
                                reply_status = "\n✅ АВТООТВЕТ ОТПРАВЛЕН В ЛС"
                                await asyncio.sleep(4)
                            except (ChatWriteForbiddenError, UserBannedInChannelError):
                                reply_status = "\n⚠️ ЛС закрыты для автоответа"
                            except FloodWaitError as fw:
                                print(f"[TG] FloodWait {fw.seconds}с при автоответе")
                                break
                            except Exception as e:
                                reply_status = f"\n⚠️ Ошибка автоответа: {e}"

                found.append((
                    f"{category}{reply_status}\n📍 Источник: Telegram @{channel}",
                    link,
                    text[:500]
                ))

            await asyncio.sleep(0.5)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Сессия аннулирована Telegram (AuthKeyDuplicatedError).")
            return found
        except FloodWaitError as fw:
            print(f"[Разведчик 1 - TG] FloodWait {fw.seconds}с — пауза в опросе каналов.")
            break
        except Exception:
            continue

    for query in TG_SEARCH_QUERIES:
        try:
            result = await client(SearchGlobalRequest(
                q=query,
                filter=InputMessagesFilterEmpty(),
                min_date=None,
                max_date=None,
                offset_rate=0,
                offset_peer=await client.get_input_entity("me"),
                offset_id=0,
                limit=15
            ))
            for msg in getattr(result, "messages", []):
                if not getattr(msg, "message", None):
                    continue
                checked_messages += 1
                peer_id = getattr(msg.peer_id, "channel_id", None) or getattr(msg.peer_id, "chat_id", None) or "dm"
                msg_id = f"tg_glob_{peer_id}_{msg.id}"
                if msg_id in seen:
                    continue

                text = clean_text(msg.message)
                txt_hash = get_text_fingerprint(text)
                if txt_hash and txt_hash in seen:
                    seen.add(msg_id)
                    continue

                seen.add(msg_id)
                if txt_hash:
                    seen.add(txt_hash)

                if not is_relevant_lead(text, source_name=f"TG Глобальный поиск ({query})"):
                    continue

                link = f"https://t.me/c/{peer_id}/{msg.id}" if peer_id != "dm" else "Личные сообщения TG"
                category = detect_category(text)
                found.append((
                    f"{category}\n📍 Источник: TG Глобальный поиск («{query}»)",
                    link,
                    text[:500]
                ))
            await asyncio.sleep(1.5)
        except AuthKeyDuplicatedError:
            print("[Разведчик 1 - TG] Сессия аннулирована Telegram (AuthKeyDuplicatedError).")
            break
        except FloodWaitError as fw:
            print(f"[Разведчик 1 - TG] FloodWait {fw.seconds}с на глобальном поиске.")
            break
        except Exception:
            continue

    print(
        f"[Разведчик 1 - TG] Площадок: {active_sources} | "
        f"Прочитано сообщений: {checked_messages} | Найдено: {len(found)} | Автоответов: {auto_replies_sent}"
    )
    return found
