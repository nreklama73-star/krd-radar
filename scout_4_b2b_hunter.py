import os, re, time, random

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
    "дизайн интерьера сочи", "отель сочи", "гостиница геленджик"
]

COMPETITOR_STOP = [
    "вывеск", "наружная реклама", "рекламное агентство", "рекламно-производствен", "типографи",
    "полиграфи", "чпу", "фрезеровк", "раскрой", "лазерная резка", "неон", "световые буквы",
    "объемные буквы", "объёмные буквы", "металлообработк", "новости", "чп ", "дтп", "знакомств",
    "работа", "ваканс", "барахолк", "объявлен", "доска", "посуда оптом", "поставщик",
    "оборудование для ресторанов", "yclients", "dikidi", "онлайн-запись", "онлайн запись"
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
    tg = [u for u in set(re.findall(r"(?:https?://t\.me/|@)([a-zA-Z0-9_]{5,32})", text))
          if u.lower() not in ["share", "joinchat", "s", "addstickers", "gmail", "mail", "yandex", "bot"] and not u.lower().endswith("bot")]
    return {"phones": phones[:2], "tg": tg[:2], "wa": wa[:2], "emails": []}

def _clean_brand_name(title):
    cleaned = re.sub(r"\b(краснодар|крд|krd|23|сочи|адлер|красная поляна|геленджик|анапа|новороссийск|туапсе|официальный канал|чат|группа)\b", "", title, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", re.sub(r"[|•—\-]+", " ", cleaned)).strip(" \"'«»")
    return cleaned if len(cleaned) >= 3 else title.strip()

def _build_horeca_pitch(title, query):
    brand = _clean_brand_name(title)
    if any(w in query.lower() for w in ["кофейн", "пекарн", "кондитер"]):
        return (
            f"Здравствуйте! Предложение для управляющего или владельца «{brand}». "
            f"Мы — производственный ЧПУ-цех DEKOR-KRD (Краснодар, доставка по всему краю и побережью): изготавливаем сервировочные подносы для кофе и завтраков "
            f"из цельной неклееной термообработанной доски (термобук, термоясень, термодуб) с пропиткой чистым натуральным льняным маслом без химии.\n\n"
            f"Для первых 10 заведений действует спеццена (от 2 150 ₽/шт. при партии от 10 шт.) + бесплатное нанесение логотипа «{brand}» и брендированная упаковка, "
            f"а также 1 пробный образец перед запуском тиража. Фото образцов и расчёт: https://dekor-23.ru"
        )
    return (
        f"Здравствуйте! Предложение для управляющего и шеф-повара «{brand}». "
        f"Мы — производственный ЧПУ-цех DEKOR-KRD (Краснодар, быстрая отправка по всему краю и побережью): изготавливаем посуду для эффектной подачи блюд "
        f"из цельной неклееной термообработанной доски (термобук, термоясень, термодуб) с пропиткой чистым натуральным льняным маслом — "
        f"разборные блюда на высокой подставке для шашлыка и закусок, доски для стейков с сокоотводом и сервировочные подносы.\n\n"
        f"Для первых 10 заведений действует спеццена (от 2 150 ₽/шт. при партии от 10 шт.) + бесплатное нанесение логотипа «{brand}», брендированная упаковка "
        f"и 1 пробный образец перед запуском тиража. Фото образцов и условия: https://dekor-23.ru"
    )

def _build_classic_pitch(title, query):
    brand = _clean_brand_name(title)
    if any(w in query.lower() for w in ["дизайн", "ремонт"]):
        return (
            f"Здравствуйте! Видел ваши проекты по интерьерам. Мы — производственный ЧПУ-цех DEKOR-KRD "
            f"(Краснодар, рабочее поле 2000×4000 мм, работаем без выходных): изготавливаем по чертежам дизайнеров 3D-панели из МДФ и массива, "
            f"декоративные перегородки, часы и столешницы из искусственного камня и сложный декор из акрила и латуни. "
            f"Будем рады стать вашим производственным подрядчиком: https://dekor-23.ru"
        )
    return (
        f"Здравствуйте! Пишу для руководства «{brand}». Мы — производственный цех DEKOR-KRD в Краснодаре: "
        f"изготавливаем яркие фасадные вывески, объёмные буквы, интерьерные логотипы в зону ресепшн и таблички "
        f"на собственном ЧПУ-оборудовании без посредников и без выходных. Примеры работ и расчёт цены: https://dekor-23.ru"
    )

def run_b2b_hunter(seen):
    print("=== Запуск B2B-Охотника (HoReCa Краснодар + Побережье DEKOR-KRD) ===")
    leads = []
    api_id, api_hash, session_str = os.environ.get("TG_API_ID") or "", os.environ.get("TG_API_HASH") or "", (os.environ.get("TG_SESSION") or "").strip()
    if not (api_id and api_hash and session_str):
        print("[B2B-Охотник] Нет секретов TG_API_ID / TG_API_HASH / TG_SESSION")
        return leads

    try:
        from telethon.sync import TelegramClient
        from telethon.sessions import StringSession
        from telethon.tl.functions.contacts import SearchRequest
        from telethon.tl.functions.channels import GetFullChannelRequest

        queries = random.sample(HORECA_QUERIES, k=5) + random.sample(CLASSIC_B2B_QUERIES, k=1)
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for q in queries:
                if len(leads) >= MAX_LEADS_PER_RUN:
                    break
                is_horeca = q in HORECA_QUERIES
                chats = getattr(client(SearchRequest(q=q, limit=20)), "chats", [])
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
                        about = getattr(client(GetFullChannelRequest(channel=ch)).full_chat, "about", "") or ""
                    except Exception:
                        about = ""
                    if any(s in about.lower() for s in COMPETITOR_STOP):
                        continue
                    contacts = _extract_contacts(f"{title}\n{about}")
                    if not contacts["phones"]:
                        continue
                    phone_keys = [f"b2b_phone_{p}" for p in contacts["phones"]]
                    if any(pk in seen for pk in phone_keys):
                        seen.add(ch_key)
                        continue
                    seen.add(ch_key)
                    if len(brand_norm) >= 4:
                        seen.add(brand_key)
                    for pk in phone_keys:
                        seen.add(pk)
                    leads.append({
                        "title": title,
                        "url": f"https://t.me{username}" if username else f"https://t.me{str(ch.id).replace('-100', '')}/1",
                        "niche": f"🍽 HoReCa / Посуда с логотипом ({q})" if is_horeca else f"🏢 Потенциальный заказчик ({q})",
                        "contacts": contacts,
                        "pitch": _build_horeca_pitch(title, q) if is_horeca else _build_classic_pitch(title, q)
                    })
                    time.sleep(1.5)
                time.sleep(1.5)
    except Exception as e:
        print(f"[B2B-Охотник] Ошибка: {e}")
    print(f"[B2B-Охотник] Найдено заведений и заказчиков с открытыми контактами: {len(leads)}")
    return leads
