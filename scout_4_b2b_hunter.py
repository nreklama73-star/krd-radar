import os
import re
import time
import random
from datetime import datetime, timedelta, timezone

PHOTO_FACADE = "https://dekor-23.ru/images/facade-grey.jpg"
PHOTO_HORECA_COFFEE = "https://dekor-23.ru/images/horeca-1.jpg"
PHOTO_HORECA_GRILL = "https://dekor-23.ru/images/horeca-2.jpg"

HORECA_QUERIES = [
    "открытие ресторана краснодар", "новая кофейня краснодар", "открытие кафе краснодар",
    "стейк хаус краснодар", "бургерная краснодар", "гастробар краснодар",
    "ресторан краснодар", "кофейня краснодар", "шашлычная краснодар",
    "мангал краснодар", "банкетный зал краснодар", "кейтеринг краснодар", "гриль бар краснодар",
    "ресторан сочи", "гриль бар сочи", "шашлычная сочи", "кейтеринг сочи",
    "ресторан красная поляна", "гастробар красная поляна", "ресторан геленджик",
    "ресторан анапа", "гриль бар анапа", "ресторан новороссийск"
]

HOTEL_QUERIES = [
    "бутик отель сочи", "отель геленджик", "гостиница анапа",
    "отель краснодар", "гостиница краснодар", "апарт отель сочи",
    "гостевой дом геленджик", "база отдыха краснодарский край"
]

CLASSIC_B2B_QUERIES = [
    "дизайн интерьера краснодар", "студия дизайна краснодар", "ремонт под ключ краснодар",
    "вентфасад краснодар", "фасадные работы краснодар", "строительство коммерческих краснодар",
    "дизайн интерьера сочи"
]

COMPETITOR_STOP = [
    "вывеск", "наружная реклама", "рекламное агентство", "рекламно-производствен", "типографи",
    "полиграфи", "чпу", "фрезеровк", "раскрой", "лазерная резка", "неон", "световые буквы",
    "объемные буквы", "объёмные буквы", "металлообработк", "новости", "чп ", "дтп", "знакомств",
    "работа", "ваканс", "барахолк", "объявлен", "доска", "посуда оптом", "поставщик",
    "оборудование для ресторанов", "yclients", "dikidi", "онлайн-запись", "онлайн запись",
    "афиша", "купоны", "скидки города", "отзывы", "черный список", "подслушано", "каталог", "агрегатор"
]

CONTACT_CONTEXT_HINTS = [
    "тел", "whatsapp", "ватсап", "вотсап", "wa", "заказ", "бронь", "резерв",
    "менеджер", "администратор", "директор", "управляющ", "сотрудничеств", "связ", "+7", "89", "8 (9", "8-9"
]

MAX_LEADS_PER_RUN = 5
MAX_CHANNEL_INACTIVE_DAYS = 60

def _extract_valid_mobile_contacts(text):
    phones = []
    raw_matches = re.findall(r"(?:\+7|8)[\s\-\(\.\]*9\d{2}[\s\-\)\.\]*\d{3}[\s\-\.\]*\d{2}[\s\-\.\]*\d{2}", text)
    for p in raw_matches:
        d = re.sub(r"\D", "", p)
        if len(d) == 11:
            d = "7" + d[1:] if d.startswith("8") else d
            if d.startswith("79") and len(set(d[2:])) > 3 and "1234567" not in d:
                if d not in phones:
                    phones.append(d)

    wa_links = re.findall(r"https?://(?:wa\.me|api\.whatsapp\.com/send\?phone=)(79\d{9})", text)
    for w in wa_links:
        if w not in phones:
            phones.insert(0, w)

    tg = [
        u for u in set(re.findall(r"(?:https?://t\.me/|@)([a-zA-Z0-9_]{5,32})", text))
        if u.lower() not in [
            "share", "joinchat", "s", "addstickers", "gmail", "mail", "yandex", "bot", "admin",
            "channel", "chat", "info", "news", "support", "help"
        ]
        and not u.lower().endswith("bot")
    ]
    return {"phones": phones[:2], "tg": tg[:2], "wa": wa_links[:2], "emails": []}

def _clean_brand_name(title):
    cleaned = re.sub(
        r"\b(краснодар|крд|krd|23|сочи|адлер|красная поляна|геленджик|анапа|новороссийск|туапсе|официальный канал|чат|группа)\b",
        "",
        title,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(r"\s+", " ", re.sub(r"[|•—\-]+", " ", cleaned)).strip(" \"'«»")
    return cleaned if len(cleaned) >= 3 else title.strip()

def _build_horeca_pitch(title, query):
    brand = _clean_brand_name(title)
    if any(w in query.lower() for w in ["кофейн", "пекарн", "кондитер"]):
        text = (
            f"Здравствуйте! Предложение для управляющего «{brand}».\n"
            f"Мы — мастерская DEKOR-KRD (Краснодар, доставка по ЮФО): изготавливаем подносы, пашотницы и менажницы для кофе и завтраков "
            f"из массива кавказского ясеня с пропиткой натуральным пищевым маслом и воском.\n\n"
            f"• Изделия из ясеня — от 3 400 до 6 800 ₽ (оптовые скидки от 10 и 30 шт.)\n"
            f"• Глубокая гравировка логотипа «{brand}»\n"
            f"• Изготовление нестандартных форм под вашу подачу\n\n"
            f"Каталог и оптовый прайс: https://dekor-23.ru/horeca.html\n"
            f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
        )
        return text, PHOTO_HORECA_COFFEE

    text = (
        f"Здравствуйте! Предложение для управляющего и шеф-повара «{brand}».\n"
        f"Мы — мастерская DEKOR-KRD (Краснодар, доставка по краю и побережью): изготавливаем посуду для эффектной подачи блюд "
        f"из массива кавказского ясеня — стейк-доски с кровостоком и соусником, платтер-подносы для шашлыка и гриля, менажницы.\n\n"
        f"• Сервировочные доски и подносы — от 3 400 до 6 800 ₽ (оптовые скидки от 10 и 30 шт.)\n"
        f"• Нанесение логотипа «{brand}» и адаптация размеров под ваше меню\n\n"
        f"Каталог и оптовый прайс: https://dekor-23.ru/horeca.html\n"
        f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
    )
    return text, PHOTO_HORECA_GRILL

def _build_hotel_pitch(title):
    brand = _clean_brand_name(title)
    text = (
        f"Здравствуйте! Предложение для руководства «{brand}».\n"
        f"Мы — производственная мастерская DEKOR-KRD (Краснодар, работаем по всему краю и побережью): "
        f"изготавливаем под ключ премиальное оформление и оснащение для отелей и гостиниц:\n\n"
        f"• Объёмные 3D-фасады, входные группы и световые вывески с LED-подсветкой\n"
        f"• Навигационные таблички, дверные номерки и ресепшн-стойки из массива, акрила и композита\n"
        f"• Сервировочные подносы и посуда из массива ясеня с гравировкой логотипа «{brand}» для завтраков и рум-сервиса\n\n"
        f"Примеры работ и каталог: https://dekor-23.ru\n"
        f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
    )
    return text, PHOTO_FACADE

def _build_classic_pitch(title, query):
    brand = _clean_brand_name(title)
    if any(w in query.lower() for w in ["дизайн", "ремонт"]):
        text = (
            f"Здравствуйте! Видел ваши проекты по интерьерам. Мы — мастерская DEKOR-KRD "
            f"(Краснодар, ул. им. Котлярова Н.С., 6, стол 2000×4000 мм): изготавливаем на заказ по вашим чертежам полигональные 3D-панели, "
            f"изделия из акрилового камня с термовакуумной формовкой, дизайнерские зеркала и мебель.\n\n"
            f"• Высокоточный раскрой листовых материалов (АКП, МДФ, фанера, акрил, камень) — от 40 ₽ / пог. м\n"
            f"• Индивидуальная адаптация размеров и отделки под ваш проект\n\n"
            f"Портфолио и прайс: https://dekor-23.ru/#cnc-facade\n"
            f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
        )
        return text, PHOTO_FACADE

    text = (
        f"Здравствуйте! Пишу для руководства «{brand}». Мы — производственная компания DEKOR-KRD в Краснодаре "
        f"(собственный цех, стол 2000×4000 мм): проектируем и изготавливаем под ключ полигональные 3D-фасадные кассеты и входные группы с LED-подсветкой, "
        f"а также выполняем раскрой и V-пазовку композита (45–50 ₽ / пог. м).\n\n"
        f"• 3D-фасады и входные группы под ключ — от 12 000 ₽ / м²\n"
        f"• Раскрой по чертежам DXF/CDR из нашего или вашего материала\n\n"
        f"Примеры работ и расчёт: https://dekor-23.ru/#cnc-facade\n"
        f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
    )
    return text, PHOTO_FACADE

def run_b2b_hunter(seen):
    print("=== Запуск B2B-Охотника (только живые мобильные +7 9xx и TG менеджеров) ===")
    leads = []
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = (os.environ.get("TG_SESSION") or "").strip()

    if not (api_id and api_hash and session_str):
        print("[B2B-Охотник] Нет секретов TG_API_ID / TG_API_HASH / TG_SESSION")
        return leads

    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=MAX_CHANNEL_INACTIVE_DAYS)

    try:
        from telethon.sync import TelegramClient
        from telethon.sessions import StringSession
        from telethon.tl.functions.contacts import SearchRequest
        from telethon.tl.functions.channels import GetFullChannelRequest
        from telethon.errors import FloodWaitError

        queries = (
            random.sample(HORECA_QUERIES, k=3)
            + random.sample(HOTEL_QUERIES, k=2)
            + random.sample(CLASSIC_B2B_QUERIES, k=2)
        )

        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for q in queries:
                if len(leads) >= MAX_LEADS_PER_RUN:
                    break

                is_horeca = q in HORECA_QUERIES
                is_hotel = q in HOTEL_QUERIES
                try:
                    chats = getattr(client(SearchRequest(q=q, limit=20)), "chats", [])
                except FloodWaitError as fw:
                    print(f"[B2B-Охотник] Пауза Telegram {fw.seconds} сек.")
                    if fw.seconds <= 30:
                        time.sleep(fw.seconds + 1)
                        continue
                    break

                random.shuffle(chats)

                for ch in chats:
                    if len(leads) >= MAX_LEADS_PER_RUN:
                        break

                    ch_key = f"tg_b2b_{ch.id}"
                    title = getattr(ch, "title", "") or ""
                    username = getattr(ch, "username", None)

                    if ch_key in seen or not title or any(s in title.lower() for s in COMPETITOR_STOP):
                        continue

                    brand_norm = re.sub(r"[^a-zа-яё0-9]", "", _clean_brand_name(title).lower())
                    brand_key = f"b2b_brand_{brand_norm}"
                    if len(brand_norm) >= 4 and brand_key in seen:
                        seen.add(ch_key)
                        continue

                    try:
                        full_info = client(GetFullChannelRequest(channel=ch)).full_chat
                        about = getattr(full_info, "about", "") or ""
                    except Exception:
                        about = ""

                    if any(s in about.lower() for s in COMPETITOR_STOP):
                        seen.add(ch_key)
                        continue

                    recent_texts = []
                    try:
                        msgs = client.get_messages(ch, limit=3)
                        if not msgs or not msgs[0].date or msgs[0].date < cutoff_dt:
                            seen.add(ch_key)
                            continue
                        recent_texts = [m.text or "" for m in msgs if m and m.text]
                    except Exception:
                        continue

                    combined_text = f"{title}\n{about}\n" + "\n".join(recent_texts)
                    if not any(h in combined_text.lower() for h in CONTACT_CONTEXT_HINTS):
                        continue

                    contacts = _extract_valid_mobile_contacts(combined_text)
                    if username:
                        contacts["tg"] = [u for u in contacts["tg"] if u.lower() != username.lower()]

                    if not contacts["phones"] and not contacts["tg"]:
                        continue

                    phone_keys = [f"b2b_phone_{p}" for p in contacts["phones"]]
                    tg_keys = [f"b2b_tg_{u.lower()}" for u in contacts["tg"]]

                    if any(pk in seen for pk in phone_keys) or any(tk in seen for tk in tg_keys):
                        seen.add(ch_key)
                        continue

                    seen.add(ch_key)
                    if len(brand_norm) >= 4:
                        seen.add(brand_key)
                    for pk in phone_keys:
                        seen.add(pk)
                    for tk in tg_keys:
                        seen.add(tk)

                    if is_horeca:
                        pitch_text, photo_url = _build_horeca_pitch(title, q)
                        niche_label = f"🍽 HoReCa / Посуда с логотипом ({q})"
                    elif is_hotel:
                        pitch_text, photo_url = _build_hotel_pitch(title)
                        niche_label = f"🏨 Отель / Входная группа, таблички, подносы ({q})"
                    else:
                        pitch_text, photo_url = _build_classic_pitch(title, q)
                        niche_label = f"🏢 Стройка / Дизайн / 3D-фасады ({q})"

                    leads.append({
                        "title": title,
                        "url": f"https://t.me/{username}" if username else f"https://t.me/c/{str(ch.id).replace('-100', '')}/1",
                        "niche": niche_label,
                        "contacts": contacts,
                        "pitch": pitch_text,
                        "photo": photo_url
                    })
                    time.sleep(1.5)

                time.sleep(1.5)

    except Exception as e:
        print(f"[B2B-Охотник] Ошибка: {e}")

    print(f"[B2B-Охотник] Найдено живых B2B-клиентов с мобильными/TG: {len(leads)}")
    return leads
