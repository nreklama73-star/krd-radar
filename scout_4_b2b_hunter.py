import re
import asyncio
import urllib.parse
from telethon.errors import AuthKeyDuplicatedError
from analyzer import clean_text

B2B_SEARCH_KEYWORDS = [
    "фасадные кассеты краснодар",
    "монтаж вентфасада краснодар",
    "входная группа краснодар",
    "фрезеровка композита краснодар",
    "согласование вывески краснодар",
    "дизайнер интерьера краснодар",
    "комплектация объектов краснодар",
    "отделка коммерческих помещений краснодар",
    "открытие ресторана краснодар",
    "бренд шеф краснодар",
    "посуда для ресторана краснодар"
]

B2B_NOISE_STOP = [
    "чп краснодар", "продам ", "продаю ", "квартира", "ипотек", "аренд",
    "концерт", "билет", "спектакль", "афиша", "китай", "guangzhou",
    "мебель на заказ", "кухни на заказ", "шкафы-купе", "фасады мдф",
    "собственное производство", "свой цех", "раскрой лдсп", "липецк", "москва"
]

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

def _normalize_phone(raw_phone: str) -> str:
    digits = re.sub(r'\D', '', raw_phone)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    return digits

def _build_b2b_pitch(kw: str) -> str:
    k = kw.lower()
    if "ресторан" in k or "шеф" in k or "посуд" in k:
        return (
            "Здравствуйте! Производственный цех DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6). "
            "Изготавливаем на ЧПУ премиальную сервировочную посуду из массива ясеня для ресторанов и баров "
            "(стейк-доски, шашлычные подносы, менажницы, от 3 400 ₽, оптовые скидки от 10 и 30 шт.) "
            "с пропиткой маслом и воском и гравировкой логотипа заведения. Отправим каталог по запросу!"
        )
    if "дизайн" in k or "комплектац" in k:
        return (
            "Здравствуйте! Производственный цех DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6). "
            "Сотрудничаем с дизайнерами интерьеров и студиями комплектации без посредников: "
            "изделия из акрилового камня (радиусные подоконники с конвекцией, термоформованные бра), "
            "резные 3D-перегородки, дизайнерские зеркала, элементы из массива, латуни и акрила (стол ЧПУ 2000×4000 мм). "
            "Точно соблюдаем чертежи и сроки объекта. Будем рады сотрудничеству!"
        )
    return (
        "Здравствуйте! Производственный цех DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6). "
        "Предлагаем услуги ЧПУ-раскроя и V-пазовки АКП на столе 2000×4000 мм (от 45–50 ₽/м.п.), "
        "изготовление фасадных кассет, входных групп, козырьков и архитектурных 3D-фасадов с LED-подсветкой (от 12 000 ₽/м²). "
        "Пришлите развёртку или ТЗ — рассчитаем стоимость за 15 минут!"
    )

async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (только живые мобильные +7 9xx и TG менеджеров) ===")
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
                if any(st in t_low for st in B2B_NOISE_STOP):
                    continue

                phones = PHONE_RE.findall(text)
                tgs = [u for u in TG_USER_RE.findall(text) if u.lower() not in ("gmail", "mail", "yandex")]

                sender_uname = ""
                try:
                    sender = await msg.get_sender()
                    if sender and getattr(sender, "username", None):
                        sender_uname = sender.username
                        if sender_uname not in tgs:
                            tgs.insert(0, sender_uname)
                except Exception:
                    pass

                if not phones and not tgs:
                    continue

                norm_phone = _normalize_phone(phones[0]) if phones else ""
                primary_tg = tgs[0] if tgs else ""
                contact_key = f"b2b_{norm_phone or primary_tg}"
                if contact_key in seen:
                    continue
                seen.add(contact_key)

                chat_title = getattr(getattr(msg, "chat", None), "title", "Telegram")
                p_str = ", ".join(set(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in dict.fromkeys(tgs)) if tgs else "—"

                pitch = _build_b2b_pitch(kw)
                enc_pitch = urllib.parse.quote(pitch)
                action_links = []
                if norm_phone:
                    action_links.append(f"💬 Написать в WhatsApp (готовое КП): https://wa.me/{norm_phone}?text={enc_pitch}")
                    action_links.append(f"🟦 Написать в MAX: https://max.ru/u/{norm_phone}")
                if primary_tg:
                    action_links.append(f"✈️ Написать в Telegram (готовое КП): https://t.me/{primary_tg}?text={enc_pitch}")

                links_block = "\n  " + "\n  ".join(action_links) if action_links else ""
                found_contacts.append(
                    f"🏢 <b>{chat_title}</b> (запрос: {kw})\n"
                    f"📞 Моб: {p_str} | 💬 TG: {t_str}\n"
                    f"📝 {text[:200]}{links_block}\n"
                    f"📋 Текст КП: <i>{pitch}</i>"
                )
            await asyncio.sleep(0.4)
        except AuthKeyDuplicatedError:
            print("[B2B-Охотник] Ошибка: AuthKeyDuplicatedError.")
            break
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено живых B2B-клиентов с мобильными/TG: {len(found_contacts)}")
    return found_contacts
