import re
import asyncio
from telethon.errors import AuthKeyDuplicatedError
from analyzer import clean_text

B2B_SEARCH_KEYWORDS = [
    "рекламное агентство краснодар", "наружная реклама краснодар",
    "вывески краснодар", "фасадные работы краснодар",
    "мебель на заказ краснодар", "дизайн интерьера краснодар",
    "ресторан краснодар", "посуда horeca"
]

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (только живые мобильные +7 9xx и TG менеджеров) ===")
    found_contacts = []
    if client is None:
        print("[B2B-Охотник] Пропуск: нет активного клиента Telethon.")
        return found_contacts

    for kw in B2B_SEARCH_KEYWORDS[:4]:
        try:
            async for msg in client.iter_messages(None, search=kw, limit=15):
                if not msg or not msg.message:
                    continue
                text = clean_text(msg.message)
                phones = PHONE_RE.findall(text)
                tgs = TG_USER_RE.findall(text)
                if not phones and not tgs:
                    continue
                contact_key = f"b2b_{phones[0] if phones else tgs[0]}"
                if contact_key in seen:
                    continue
                seen.add(contact_key)
                p_str = ", ".join(set(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in set(tgs)) if tgs else "—"
                found_contacts.append(f"• Запрос: {kw}\n  Моб: {p_str} | TG: {t_str}\n  Контекст: {text[:180]}")
            await asyncio.sleep(0.5)
        except AuthKeyDuplicatedError:
            print("[B2B-Охотник] Ошибка: AuthKeyDuplicatedError.")
            break
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено живых B2B-клиентов с мобильными/TG: {len(found_contacts)}")
    return found_contacts
