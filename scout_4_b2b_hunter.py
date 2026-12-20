import re
import asyncio
import urllib.parse
from datetime import datetime, timezone, timedelta
from telethon.errors import AuthKeyDuplicatedError
from analyzer import clean_text, get_text_fingerprint

MAX_AGE_DAYS = 7

B2B_SEARCH_KEYWORDS = [
    "фасадные кассеты краснодар",
    "монтаж вентфасада краснодар",
    "фрезеровка композита краснодар",
    "входная группа краснодар",
    "дизайнер интерьера краснодар",
    "комплектация объектов краснодар",
    "отделка коммерческих помещений краснодар",
    "открытие ресторана краснодар"
]

STOP_WORDS = (
    "собственное производство", "свой цех", "кухни на заказ", "мебель на заказ",
    "шкафы-купе", "фасады мдф", "раскрой лдсп", "продажа квартир", "ипотека",
    "концерт", "билеты", "китай", "из китая", "маркетплейс", "липецк", "москва", "красноярск",
    "фабрика жалюзи", "рулонные шторы", "сеть магазинов", "разнорабочие", "монолит",
    "требуются", "вакансия", "оплата каждый день", "снг"
)

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

STANDARD_B2B_KP = (
    "Здравствуйте! Производственное бюро DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6). "
    "Выполняем на собственном ЧПУ-оборудовании (рабочее поле 2000×4000 мм): "
    "изготовление 3D-фасадных кассет из АКП с LED-подсветкой, ЧПУ-раскрой и V-пазовку композита (от 45 ₽/м.п.), "
    "термовакуумную формовку акрилового камня (подоконники, светильники-бра), интерьерные перегородки и посуду HoReCa из массива ясеня. "
    "Готовы рассчитать ваш проект за 15 минут по эскизам или ТЗ. Тел.: +7 927 117-92-01, +7 937 225-74-78."
)

def _normalize_phone(raw: str) -> str:
    digits = re.sub(r'\D', '', raw)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    return digits

async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (целевые заказчики Краснодар / ЮФО без повторов) ===")
    found_contacts = []
    if client is None:
        return found_contacts

    cutoff_date = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)

    for kw in B2B_SEARCH_KEYWORDS:
        try:
            async for msg in client.iter_messages(None, search=kw, limit=15):
                if not msg or not msg.message:
                    continue
                if msg.date and msg.date < cutoff_date:
                    continue

                text = clean_text(msg.message)
                t_low = text.lower()

                if any(sw in t_low for sw in STOP_WORDS):
                    continue

                fp = get_text_fingerprint(text)
                if fp and (f"fp_{fp}" in seen or f"b2b_fp_{fp}" in seen):
                    continue

                phones = PHONE_RE.findall(text)
                tgs = [u for u in TG_USER_RE.findall(text) if u.lower() not in ("gmail", "mail", "yandex", "bk", "list", "inbox")]
                if not phones and not tgs:
                    continue

                norm_phones = [_normalize_phone(p) for p in phones if len(_normalize_phone(p)) == 11]
                norm_tgs = [u.lower() for u in tgs]

                if any(f"ph_{p}" in seen or f"b2b_ph_{p}" in seen for p in norm_phones):
                    continue
                if any(f"tg_{u}" in seen or f"b2b_tg_{u}" in seen for u in norm_tgs):
                    continue

                if fp:
                    seen.add(f"fp_{fp}")
                for p in norm_phones:
                    seen.add(f"ph_{p}")
                for u in norm_tgs:
                    seen.add(f"tg_{u}")

                chat_title = getattr(msg.chat, "title", "Чат Краснодар") if getattr(msg, "chat", None) else "Чат Краснодар"
                safe_title = str(chat_title).replace("<", "&lt;").replace(">", "&gt;")
                safe_snippet = text[:240].replace("<", "&lt;").replace(">", "&gt;")

                action_btns = []
                if norm_phones:
                    wa_url = f"https://wa.me/{norm_phones[0]}?text={urllib.parse.quote(STANDARD_B2B_KP)}"
                    action_btns.append(f'<a href="{wa_url}">💬 Открыть WhatsApp с готовым КП</a>')
                if tgs:
                    action_btns.append(f'<a href="https://t.me/{tgs[0]}">✈️ Написать в Telegram (@{tgs[0]})</a>')

                p_str = ", ".join(dict.fromkeys(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in dict.fromkeys(tgs)) if tgs else "—"

                card = (
                    f"🏢 <b>{safe_title}</b> (поиск: {kw})\n"
                    f"📞 Тел: {p_str} | 💬 TG: {t_str}\n"
                    f"📝 {safe_snippet}...\n"
                    f"{' | '.join(action_btns)}"
                )
                found_contacts.append(card)
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            break
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено новых целевых B2B-клиентов: {len(found_contacts)}")
    return found_contacts
