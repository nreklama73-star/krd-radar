import os
import re
import asyncio
from telethon.tl.functions.messages import SearchGlobalRequest
from telethon.tl.types import InputMessagesFilterEmpty
from telethon.errors import FloodWaitError, AuthKeyDuplicatedError
from analyzer import clean_text, get_text_fingerprint

B2B_SEARCH_QUERIES = [
    "фасадные работы краснодар",
    "монтаж акп краснодар",
    "рекламное агентство краснодар",
    "производство вывесок краснодар",
    "мебельный цех краснодар",
    "дизайнер интерьера краснодар",
    "ресторан шеф повар краснодар",
    "комплектация ресторанов посуда",
]

B2B_CONTACTS_FILE = "b2b_contacts.txt"

MOBILE_RE = re.compile(r"(?:\+7|8)[\s\-\(\)]*9\d{2}[\s\-\(\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}")
TG_USER_RE = re.compile(r"@[a-zA-Z0-9_]{5,32}")


def _load_contacts():
    if not os.path.exists(B2B_CONTACTS_FILE):
        with open(B2B_CONTACTS_FILE, "w", encoding="utf-8") as f:
            pass
        return set()
    with open(B2B_CONTACTS_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def _save_contacts(items):
    with open(B2B_CONTACTS_FILE, "w", encoding="utf-8") as f:
        for item in sorted(list(items))[-10000:]:
            f.write(item + "\n")


async def run_b2b_hunter(client, notify_callback=None):
    print("=== Запуск B2B-Охотника (только живые мобильные +7 9xx и TG менеджеров) ===")
    known = _load_contacts()
    new_count = 0

    for query in B2B_SEARCH_QUERIES:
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
                raw = getattr(msg, "message", None)
                if not raw:
                    continue

                phones = MOBILE_RE.findall(raw)
                tg_handles = [
                    u for u in TG_USER_RE.findall(raw)
                    if not u.lower().endswith("bot")
                ]

                if not phones and not tg_handles:
                    continue

                text = clean_text(raw)
                fp = get_text_fingerprint(text)
                if not fp or fp in known:
                    continue

                known.add(fp)
                new_count += 1

                contact_line = ", ".join(list(dict.fromkeys(phones + tg_handles))[:4])
                if notify_callback:
                    notify_callback(
                        f"📇 НОВЫЙ B2B-КОНТАКТ ({query})\n"
                        f"☎️ Контакты: {contact_line}\n\n"
                        f"📝 Описание:\n{text[:450]}"
                    )
                await asyncio.sleep(0.5)

            await asyncio.sleep(1.5)
        except AuthKeyDuplicatedError:
            print("[B2B-Охотник] Сессия аннулирована Telegram (AuthKeyDuplicatedError).")
            break
        except FloodWaitError as fw:
            print(f"[B2B-Охотник] FloodWait {fw.seconds}с.")
            break
        except Exception as e:
            print(f"[B2B-Охотник] Ошибка по запросу '{query}': {e}")
            continue

    _save_contacts(known)
    print(f"[B2B-Охотник] Найдено живых B2B-клиентов с мобильными/TG: {new_count}")
    return new_count
