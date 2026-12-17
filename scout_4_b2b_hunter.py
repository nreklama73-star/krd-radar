import os
import re
import time
import random

PHOTO_FACADE = "https://dekor-23.ru/images/facade-grey.jpg"
PHOTO_HORECA_COFFEE = "https://dekor-23.ru/images/horeca-1.jpg"
PHOTO_HORECA_GRILL = "https://dekor-23.ru/images/horeca-2.jpg"

HORECA_QUERIES = [
    "скоро открытие кофейня краснодар", "открытие ресторана краснодар", "новая кофейня краснодар",
    "открытие пекарни краснодар", "стейк хаус краснодар", "бургерная краснодар", "гастробар краснодар",
    "ресторан краснодар", "кофейня краснодар", "кондитерская краснодар", "шашлычная краснодар",
    "мангал краснодар", "банкетный зал краснодар", "кейтеринг краснодар", "пивной бар краснодар",
    "ресторан сочи", "гриль бар сочи", "шашлычная сочи", "банкетный зал сочи", "кейтеринг сочи",
    "ресторан адлер", "ресторан красная поляна", "гастробар красная поляна", "ресторан геленджик",
    "шашлычная геленджик", "банкетный зал геленджик", "ресторан анапа", "гриль бар анапа",
    "ресторан новороссийск", "шашлычная новороссийск", "банкетный зал новороссийск", "ресторан туапсе"
]

CLASSIC_B2B_QUERIES = [
    "дизайн интерьера краснодар", "студия дизайна краснодар", "ремонт квартир под ключ краснодар",
    "салон красоты краснодар", "стоматология краснодар", "детейлинг краснодар",
    "дизайн интерьера сочи", "отель сочи", "гостиница геленджик", "бутик отель краснодар"
]

COMPETITOR_STOP = [
    "вывеск", "наружная реклама", "рекламное агентство", "рекламно-производствен", "типографи",
    "полиграфи", "чпу", "фрезеровк", "раскрой", "лазерная резка", "неон", "световые буквы",
    "объемные буквы", "объёмные буквы", "металлообработк", "новости", "чп ", "дтп", "знакомств",
    "работа", "ваканс", "барахолк", "объявлен", "доска", "посуда оптом", "поставщик",
    "оборудование для ресторанов", "yclients", "dikidi", "онлайн-запись", "онлайн запись",
    "афиша", "купоны", "скидки города", "отзывы", "черный список", "подслушано"
]

MAX_LEADS_PER_RUN = 5


def _extract_contacts(text):
    phones = []
    for p in re.findall(r"(?:\+7|8)[\s\-\(]*\d{3}[\s\-\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}", text):
        d = re.sub(r"\D", "", p)
        if len(d) == 11:
            d = "7" + d[1:] if d.startswith("8") else d
            if d not in phones:
                phones.append(d)

    wa = list(set(re.findall(r"https?://(?:wa\.me|api\.whatsapp\.com/send\?phone=)(\d{10,15})", text)))
    for w in wa:
        if len(w) == 11 and w.startswith("7") and w not in phones:
            phones.append(w)

    tg = [
        u for u in set(re.findall(r"(?:https?://t\.me/|@)([a-zA-Z0-9_]{5,32})", text))
        if u.lower() not in ["share", "joinchat", "s", "addstickers", "gmail", "mail", "yandex", "bot", "admin"]
        and not u.lower().endswith("bot")
    ]
    return {"phones": phones[:2], "tg": tg[:2], "wa": wa[:2], "emails": []}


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
            f"Здравствуйте! Предложение для управляющего или владельца «{brand}».\n"
            f"Мы — мастерская DEKOR-KRD (Краснодар, доставка по ЮФО и РФ): изготавливаем сервировочные подносы, пашотницы и менажницы для кофе и завтраков "
            f"из массива кавказского ясеня с пропиткой натуральным пищевым маслом и пчелиным воском (100% без химии).\n\n"
            f"• Изделия из ясеня — от 3 400 до 6 800 ₽ (оптовые скидки от 10 и 30 шт.)\n"
            f"• Брендирование: глубокая ЧПУ- или лазерная гравировка логотипа «{brand}»\n"
            f"• Изготовление нестандартных форм под вашу подачу\n\n"
            f"Каталог и оптовый прайс: https://dekor-23.ru/horeca.html\n"
            f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
        )
        return text, PHOTO_HORECA_COFFEE

    text = (
        f"Здравствуйте! Предложение для управляющего и шеф-повара «{brand}».\n"
        f"Мы — мастерская DEKOR-KRD (Краснодар, быстрая отправка по краю и побережью): изготавливаем долговечную посуду для эффектной подачи блюд "
        f"из массива кавказского ясеня (пропитка пищевым маслом и воском) — стейк-доски с кровостоком и соусником, платтер-подносы для шашлыка и гриля, поворотные менажницы.\n\n"
        f"• Сервировочные доски и подносы — от 3 400 до 6 800 ₽ (оптовые скидки от 10 и 30 шт.)\n"
        f"• Нанесение логотипа «{brand}» и адаптация размеров под ваше меню\n\n"
        f"Каталог и оптовый прайс: https://dekor-23.ru/horeca.html\n"
        f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
    )
    return text, PHOTO_HORECA_GRILL


def _build_classic_pitch(title, query):
    brand = _clean_brand_name(title)
    if any(w in query.lower() for w in ["дизайн", "ремонт"]):
        text = (
            f"Здравствуйте! Видел ваши проекты по интерьерам. Мы — мастерская DEKOR-KRD "
            f"(Краснодар, ул. им. Котлярова Н.С., 6, рабочее поле ЧПУ 2000×4000 мм): изготавливаем под заказ по вашим чертежам полигональные 3D-фасады, "
            f"бра и часы из акрилового камня с термовакуумной формовкой, дизайнерские зеркала и мебель.\n\n"
            f"• ЧПУ-раскрой листовых материалов (АКП, МДФ, фанера, акрил, камень) — от 40 ₽ / пог. м\n"
            f"• Индивидуальная адаптация размеров и отделки под ваш проект\n\n"
            f"Портфолио и прайс: https://dekor-23.ru/#cnc-facade\n"
            f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
        )
        return text, PHOTO_FACADE

    text = (
        f"Здравствуйте! Пишу для руководства «{brand}». Мы — мастерская DEKOR-KRD в Краснодаре "
        f"(собственное ЧПУ-производство, поле 2000×4000 мм): проектируем и изготавливаем под ключ полигональные 3D-фасадные кассеты и входные группы с LED-подсветкой, "
        f"а также выполняем ЧПУ-раскрой и V-пазовку композита (45–50 ₽ / пог. м).\n\n"
        f"• 3D-фасады и входные группы под ключ — от 12 000 ₽ / м²\n"
        f"• Раскрой по чертежам DXF/CDR из нашего или вашего материала\n\n"
        f"Примеры работ и расчёт: https://dekor-23.ru/#cnc-facade\n"
        f"WhatsApp / Telegram: +7 (927) 117-92-01, +7 (937) 225-74-78"
    )
    return text, PHOTO_FACADE


def run_b2b_hunter(seen):
    print("=== Запуск B2B-Охотника (HoReCa Краснодар + Побережье DEKOR-KRD) ===")
    leads = []
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = (os.environ.get("TG_SESSION") or "").strip()

    if not (api_id and api_hash and session_str):
        print("[B2B-Охотник] Нет секретов TG_API_ID / TG_API_HASH / TG_SESSION")
        return leads

    try:
        from telethon.sync import TelegramClient
        from telethon.sessions import StringSession
        from telethon.tl.functions.contacts import SearchRequest
        from telethon.tl.functions.channels import GetFullChannelRequest
        from telethon.errors import FloodWaitError

        queries = random.sample(HORECA_QUERIES, k=5) + random.sample(CLASSIC_B2B_QUERIES, k=1)

        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for q in queries:
                if len(leads) >= MAX_LEADS_PER_RUN:
                    break

                is_horeca = q in HORECA_QUERIES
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
                        continue

                    extra_text = ""
                    if not _extract_contacts(f"{title}\n{about}")["phones"]:
                        try:
                            msgs = client.get_messages(ch, limit=2)
                            extra_text = "\n".join([m.text or "" for m in msgs if m])
                        except Exception:
                            extra_text = ""

                    contacts = _extract_contacts(f"{title}\n{about}\n{extra_text}")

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

                    pitch_text, photo_url = (
                        _build_horeca_pitch(title, q) if is_horeca else _build_classic_pitch(title, q)
                    )

                    leads.append({
                        "title": title,
                        "url": f"https://t.me/{username}" if username else f"https://t.me/c/{str(ch.id).replace('-100', '')}/1",
                        "niche": f"🍽 HoReCa / Посуда с логотипом ({q})" if is_horeca else f"🏢 Потенциальный заказчик ({q})",
                        "contacts": contacts,
                        "pitch": pitch_text,
                        "photo": photo_url
                    })
                    time.sleep(1.5)

                time.sleep(1.5)

    except Exception as e:
        print(f"[B2B-Охотник] Ошибка: {e}")

    print(f"[B2B-Охотник] Найдено заведений и заказчиков с открытыми контактами: {len(leads)}")
    return leads
