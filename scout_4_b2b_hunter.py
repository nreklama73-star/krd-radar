import re
import asyncio
import urllib.parse
from telethon.errors import AuthKeyDuplicatedError
from analyzer import clean_text

B2B_SEARCH_KEYWORDS = [
    "фасадные кассеты краснодар", "монтаж вентфасада краснодар",
    "входная группа краснодар", "фрезеровка композита краснодар",
    "дизайнер интерьера краснодар", "комплектация объектов краснодар",
    "отделка коммерческих помещений краснодар", "рекламное агентство краснодар",
    "открытие ресторана краснодар", "бренд шеф краснодар"
]

B2B_STOP = (
    "собственное производство", "свой цех", "кухни на заказ", "мебель на заказ",
    "шкафы-купе", "фасады мдф", "пленка пвх", "раскрой лдсп", "присадка",
    "квартир", "ипотек", "риэлтор", "чп краснодар", "концерт", "спектакль",
    "товары из китая", "керамогранит", "жалюзи", "ваканси", "требуются"
)

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

def _make_b2b_wa_link(phone_raw: str, kw: str) -> str:
    digits = re.sub(r'\D', '', phone_raw)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    if len(digits) != 11:
        return ""
    if "ресторан" in kw or "шеф" in kw:
        msg = (
            "Здравствуйте! На связи Армен, мастерская DEKOR-KRD (Краснодар, ул. им. Котлярова Н.С., 6). "
            "Изготавливаем на ЧПУ сервировочную посуду из массива кавказского ясеня (стейк-доски, шашлычницы, менажницы с гравировкой логотипа). "
            "Буду рад отправить каталог и оптовый прайс для вашего заведения!"
        )
    else:
        msg = (
            "Здравствуйте! На связи Армен, производственный цех DEKOR-KRD (Краснодар, ул. им. Котлярова Н.С., 6). "
            "Выполняем ЧПУ-раскрой и V-пазовку АКП (стол 2000×4000 мм), 3D-фасадные кассеты, изделия из акрилового камня и интерьерный декор по чертежам. "
            "Буду рад сотрудничеству по вашим объектам!"
        )
    return f"https://wa.me/{digits}?text={urllib.parse.quote(msg)}"

async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (только целевые заказчики Краснодара с WhatsApp/TG) ===")
    found_contacts = []
    if client is None:
        print("[B2B-Охотник] Пропуск: нет активного клиента Telethon.")
        return found_contacts

    for kw in B2B_SEARCH_KEYWORDS:
        try:
            async for msg in client.iter_messages(None, search=kw, limit=15):
                if not msg or not msg.message:
                    continue
                text = clean_text(msg.message)
                t_low = text.lower()
                if any(s in t_low for s in B2B_STOP):
                    continue
                phones = PHONE_RE.findall(text)
                tgs = [u for u in TG_USER_RE.findall(text) if u.lower() not in ("gmail", "mail", "yandex", "bot")]
                if not phones and not tgs:
                    continue
                contact_key = f"b2b_{phones[0] if phones else tgs[0]}"
                if contact_key in seen:
                    continue
                seen.add(contact_key)
                p_str = ", ".join(set(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in set(tgs)) if tgs else "—"
                wa_line = ""
                if phones:
                    wa_url = _make_b2b_wa_link(phones[0], kw)
                    if wa_url:
                        wa_line = f"\n  💬 Написать в WhatsApp в 1 клик: {wa_url}"
                found_contacts.append(
                    f"🏢 Поиск: {kw}\n  📞 Моб: {p_str} | 💬 TG: {t_str}{wa_line}\n  📝 {text[:220]}"
                )
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            print("[B2B-Охотник] Ошибка: AuthKeyDuplicatedError.")
            break
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено целевых B2B-клиентов: {len(found_contacts)}")
    return found_contacts
