import re
import random
import asyncio
from datetime import datetime, timedelta, timezone
from telethon.errors import AuthKeyDuplicatedError, FloodWaitError
from telethon.tl.types import User
from analyzer import clean_text

B2B_SEARCH_KEYWORDS = [
    "рекламное агентство краснодар",
    "наружная реклама краснодар",
    "вывески краснодар",
    "фасадные работы краснодар",
    "вентфасад краснодар",
    "мебель на заказ краснодар",
    "дизайн интерьера краснодар",
    "ресторан краснодар",
    "кафе краснодар",
    "посуда horeca",
    "наружная реклама сочи",
    "фасадные работы новороссийск"
]

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

STOP_B2B = [
    "ваканси", "резюме", "грузчик", "разнорабоч", "такси", "кредит",
    "займ", "казино", "ставк", "крипт", "знакомств", "эскорт"
]

async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (только живые мобильные +7 9xx и TG менеджеров) ===")
    found_contacts = []
    if client is None:
        print("[B2B-Охотник] Пропуск: нет активного клиента Telethon.")
        return found_contacts

    min_dt = datetime.now(timezone.utc) - timedelta(days=21)
    selected_kws = random.sample(B2B_SEARCH_KEYWORDS, min(6, len(B2B_SEARCH_KEYWORDS)))

    for kw in selected_kws:
        try:
            async for msg in client.iter_messages(None, search=kw, limit=25):
                if not msg or not getattr(msg, "message", None):
                    continue
                if getattr(msg, "date", None) and msg.date < min_dt:
                    continue

                text = clean_text(msg.message)
                t_low = text.lower()
                if any(s in t_low for s in STOP_B2B):
                    continue

                phones = PHONE_RE.findall(text)
                tgs = [u for u in TG_USER_RE.findall(text) if not u.lower().endswith("bot")]

                sender = None
                try:
                    sender = await msg.get_sender()
                except Exception:
                    pass
                if isinstance(sender, User) and not getattr(sender, "bot", False):
                    s_uname = getattr(sender, "username", None)
                    if s_uname and s_uname not in tgs:
                        tgs.append(s_uname)

                if not phones and not tgs:
                    continue

                norm_phone = re.sub(r'\D', '', phones[0]) if phones else ""
                contact_key = f"b2b_{norm_phone or tgs[0].lower()}"
                if contact_key in seen:
                    continue
                seen.add(contact_key)

                chat = getattr(msg, "chat", None)
                c_title = getattr(chat, "title", None) or kw
                p_str = ", ".join(sorted(set(phones))) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in sorted(set(tgs))[:3]) if tgs else "—"

                found_contacts.append(
                    f"🏢 <b>{c_title}</b> (поиск: <i>{kw}</i>)\n"
                    f"📞 Моб: <code>{p_str}</code> | 💬 TG: {t_str}\n"
                    f"📝 {text[:220]}"
                )
                if len(found_contacts) >= 8:
                    break
            await asyncio.sleep(0.6)
        except AuthKeyDuplicatedError:
            print("[B2B-Охотник] Ошибка: AuthKeyDuplicatedError.")
            break
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 10))
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено живых B2B-клиентов с мобильными/TG: {len(found_contacts)}")
    return found_contacts
