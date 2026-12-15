import os
import re
import time
import random
import urllib.parse

HORECA_QUERIES = [
    # Краснодар
    "скоро открытие кофейня краснодар",
    "открытие ресторана краснодар",
    "новая кофейня краснодар",
    "открытие пекарни краснодар",
    "стейк хаус краснодар",
    "бургерная краснодар",
    "гастробар краснодар",
    "ресторан краснодар",
    "кофейня краснодар",
    "кондитерская краснодар",
    "шашлычная краснодар",
    "мангал краснодар",
    "банкетный зал краснодар",
    "кейтеринг краснодар",
    "пивной бар краснодар",
    "кальянная краснодар",
    # Черноморское побережье (Сочи, Адлер, Красная Поляна, Геленджик, Анапа, Новороссийск, Туапсе)
    "ресторан сочи",
    "гриль бар сочи",
    "шашлычная сочи",
    "банкетный зал сочи",
    "кейтеринг сочи",
    "ресторан адлер",
    "ресторан красная поляна",
    "гастробар красная поляна",
    "ресторан геленджик",
    "шашлычная геленджик",
    "банкетный зал геленджик",
    "ресторан анапа",
    "гриль бар анапа",
    "ресторан новороссийск",
    "шашлычная новороссийск",
    "банкетный зал новороссийск",
    "ресторан туапсе",
    "кавказская кухня сочи",
    "кавказская кухня краснодар"
]

CLASSIC_B2B_QUERIES = [
    "дизайн интерьера краснодар",
    "студия дизайна краснодар",
    "ремонт квартир под ключ краснодар",
    "салон красоты краснодар",
    "стоматология краснодар",
    "детейлинг краснодар",
    "дизайн интерьера сочи",
    "отель сочи",
    "гостиница геленджик"
]

COMPETITOR_STOP = [
    "вывеск", "наружная реклама", "рекламное агентство", "рекламно-производствен",
    "типографи", "полиграфи", "чпу", "фрезеровк", "раскрой", "лазерная резка",
    "неон", "световые буквы", "объемные буквы", "объёмные буквы", "металлообработк",
    "новости", "чп ", "дтп", "знакомств", "работа", "ваканс", "барахолк", "объявлен",
    "доска", "посуда оптом", "поставщик", "оборудование для ресторанов",
    "yclients", "dikidi", "онлайн-запись", "онлайн запись"
]

MAX_LEADS_PER_RUN = 5

def _extract_contacts(text):
    phones_raw = re.findall(r"(?:\+7|8)[\s\-\(]*\d{3}[\s\-\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}", text)
    phones = []
    for p in phones_raw:
        digits = re.sub(r"\D", "", p)
        if len(digits) == 11:
            if digits.startswith("8"):
                digits = "7" + digits[1:]
            if digits not in phones:
                phones.append(digits)

    wa_links = list(set(re.findall(r"https?://(?:wa\.me|api\.whatsapp\.com/send\?phone=)(\d{10,15})", text)))
    for w in wa_links:
        if len(w) == 11 and w.startswith("7") and w not in phones:
            phones.append(w)

    tg_links = list(set(re.findall(r"(?:https?://t\.me/|@)([a-zA-Z0-9_]{5,32})", text)))
    tg_links = [
        u for u in tg_links
        if u.lower() not in ["share", "joinchat", "s", "addstickers", "gmail", "mail", "yandex", "bot"]
        and not u.lower().endswith("bot")
    ]

    return {
        "phones": phones[:2],
        "tg": tg_links[:2],
        "wa": wa_links[:2],
        "emails": []
    }

def _clean_brand_name(title):
    cleaned = re.sub(
        r"\b(краснодар|крд|krd|23|сочи|адлер|красная поляна|геленджик|анапа|новороссийск|туапсе|официальный канал|чат|группа)\b",
        "",
        title,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(r"[|•—\-]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" \"'«»")
    return cleaned if len(cleaned) >= 3 else title.strip()

def _normalize_brand_key(brand):
    return re.sub(r"[^a-zа-яё0-9]", "", brand.lower())

def _build_horeca_pitch(title, query):
    brand = _clean_brand_name(title)
    q_low = query.lower()
    if any(w in q_low for w in ["кофейн", "пекарн", "кондитер"]):
        return (
            f"Здравствуйте! Пишу для управляющего или владельца «{brand}». "
            f"Мы — производственный ЧПУ-цех DEKOR-KRD (Краснодар, доставка по всему краю и побережью): изготавливаем сервировочные подносы для кофе и завтраков "
            f"из 100% массива натурального дерева (дуб, ясень, бук) с покрытием только чистым натуральным льняным маслом без лаков и химии, "
            f"а также с глубокой гравировкой логотипа «{brand}» на каждом изделии.\n\n"
            f"Готовы сделать 1 пробный образец с вашим логотипом перед запуском партии. Посмотреть фото образцов и расчёт цен: https://dekor-23.ru/horeca.html"
        )
    return (
        f"Здравствуйте! Предложение для управляющего и шеф-повара «{brand}». "
        f"Мы — производственный ЧПУ-цех DEKOR-KRD (Краснодар, быстрая отправка по всему краю и побережью): изготавливаем посуду для эффектной подачи блюд "
        f"из 100% массива натурального ясеня и дуба с покрытием только чистым натуральным льняным маслом без химии — "
        f"разборные блюда на высокой подставке для шашлыка и закусок, доски для стейков с сокоотводом и сервировочные подносы с гравировкой логотипа «{brand}».\n\n"
        f"Сделаем 1 пробный образец с вашим логотипом. Фото образцов и расчёт партии: https://dekor-23.ru/horeca.html"
    )

def _build_classic_pitch(title, query):
    brand = _clean_brand_name(title)
    q_low = query.lower()
    if any(w in q_low for w in ["дизайн", "ремонт"]):
        return (
            f"Здравствуйте! Видел ваши проекты по интерьерам. Мы — производственный ЧПУ-цех DEKOR-KRD "
            f"(Краснодар, рабочее поле 2000×4000 мм, работаем без выходных): изготавливаем по чертежам дизайнеров 3D-панели из МДФ и массива, "
            f"декоративные перегородки, столешницы из искусственного камня и сложный декор из акрила и латуни. "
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

        selected_horeca = random.sample(HORECA_QUERIES, k=5)
        selected_classic = random.sample(CLASSIC_B2B_QUERIES, k=1)
        queries = selected_horeca + selected_classic

        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for q in queries:
                if len(leads) >= MAX_LEADS_PER_RUN:
                    break
                is_horeca = q in HORECA_QUERIES
                res = client(SearchRequest(q=q, limit=20))
                chats = getattr(res, "chats", [])
                random.shuffle(chats)

                for ch in chats:
                    if len(leads) >= MAX_LEADS_PER_RUN:
                        break

                    ch_key = f"tg_b2b_{ch.id}"
                    if ch_key in seen:
                        continue

                    title = getattr(ch, "title", "") or ""
                    username = getattr(ch, "username", None)
                    t_low = title.lower()

                    if not title or any(stop in t_low for stop in COMPETITOR_STOP):
                        continue

                    brand = _clean_brand_name(title)
                    brand_key = f"b2b_brand_{_normalize_brand_key(brand)}"
                    if len(_normalize_brand_key(brand)) >= 4 and brand_key in seen:
                        seen.add(ch_key)
                        continue

                    try:
                        full = client(GetFullChannelRequest(channel=ch))
                        about = getattr(full.full_chat, "about", "") or ""
                    except Exception:
                        about = ""

                    full_info = f"{title}\n{about}"
                    if any(stop in about.lower() for stop in COMPETITOR_STOP):
                        continue

                    contacts = _extract_contacts(full_info)
                    if not contacts["phones"]:
                        continue

                    # Жёсткая защита от дублей по каждому найденному номеру телефона
                    phone_keys = [f"b2b_phone_{p}" for p in contacts["phones"]]
                    if any(pk in seen for pk in phone_keys):
                        seen.add(ch_key)
                        continue

                    # Сохраняем в базу seen и канал, и бренд, и все номера телефонов
                    seen.add(ch_key)
                    if len(_normalize_brand_key(brand)) >= 4:
                        seen.add(brand_key)
                    for pk in phone_keys:
                        seen.add(pk)

                    if is_horeca:
                        niche = f"🍽 HoReCa / Посуда с логотипом ({q})"
                        pitch = _build_horeca_pitch(title, q)
                    else:
                        niche = f"🏢 Потенциальный заказчик ({q})"
                        pitch = _build_classic_pitch(title, q)

                    leads.append({
                        "title": title,
                        "url": f"https://t.me/{username}" if username else f"https://t.me/c/{str(ch.id).replace('-100', '')}/1",
                        "niche": niche,
                        "contacts": contacts,
                        "pitch": pitch
                    })
                    time.sleep(1.5)
                time.sleep(1.5)
