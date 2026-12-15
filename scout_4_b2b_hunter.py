import os
import re
import json
import time
import random
import urllib.parse
import urllib.request
from analyzer import clean_text

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

# Ищем ИМЕННО конечных заказчиков (бизнес Краснодара, которому нужны вывески, фасад, интерьер, подарки),
# а НЕ рекламные агентства и цеха с собственными станками!
TG_CLIENT_QUERIES = [
    "салон красоты краснодар",
    "кофейня краснодар",
    "кафе ресторан краснодар",
    "барбершоп краснодар",
    "стоматология краснодар",
    "медицинский центр краснодар",
    "фитнес клуб краснодар",
    "автосервис детейлинг краснодар",
    "отель гостиница краснодар",
    "магазин одежды краснодар",
    "цветы доставка краснодар",
    "пекарня кондитерская краснодар",
    "застройщик жк краснодар",
    "дизайн студия интерьера краснодар",
    "ремонт квартир под ключ краснодар"
]

# Жёсткий стоп-лист: убираем конкурентов и цеха со своими станками
COMPETITOR_STOP = [
    "вывеск", "наружная реклама", "рекламн", "типограф", "полиграф",
    "чпу", "фрезер", "лазерн", "раскрой", "металлообработ", "неонов",
    "буквы", "печать", "баннер", "широкоформат", "плоттер", "гравировк"
]

MAX_LEADS_PER_RUN = 5

OSM_CLIENT_CATEGORIES = {
    "beauty": "Салон красоты / бьюти-студия (нужна вывеска, световой короб, интерьерное панно)",
    "hairdresser": "Парикмахерская / барбершоп (нужна вывеска, логотип на стену, таблички)",
    "cafe": "Кафе / кофейня (нужна фасадная вывеска, меню-борды, декор интерьера)",
    "restaurant": "Ресторан (нужна входная группа, вывеска, деревянный/акриловый декор)",
    "dentist": "Стоматология (нужна вывеска, навигация, таблички на кабинеты)",
    "clinic": "Медцентр / клиника (нужен фасад из АКП, вывеска, информационные стенды)",
    "car_repair": "Автосервис / детейлинг (нужна крупная фасадная вывеска, облицовка АКП)",
    "hotel": "Отель / гостиница (нужны фасадные кассеты, номерки, таблички, VIP-сувениры)",
    "clothes": "Магазин / шоурум (нужна вывеска, логотип на ресепшн, стойки)",
    "florist": "Цветочный салон (нужна вывеска, фотозона, деревянные топперы/коробки)",
    "bakery": "Пекарня / кондитерская (нужна вывеска, штендер, меловые доски)",
    "fitness_centre": "Фитнес-клуб (нужна входная группа, вывеска, навигация раздевалок)",
    "estate_agent": "Агентство недвижимости / застройщик (нужны 3D-фасады, стенды, VIP-подарки)",
    "interior_design": "Студия дизайна интерьера (нужен подрядчик на 3D-панели, МДФ, акрил, камень)"
}

def _extract_contacts(text):
    emails = list(set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)))
    emails = [e for e in emails if not any(bad in e.lower() for bad in ["sentry", "example", "wix", "png", "jpg", "webp", "domain", "rating"])]

    phones_raw = re.findall(r"(?:\+7|8)[\s\-\(]*\d{3}[\s\-\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}", text)
    phones = []
    for p in phones_raw:
        digits = re.sub(r"\D", "", p)
        if len(digits) == 11:
            if digits.startswith("8"):
                digits = "7" + digits[1:]
            if digits not in phones:
                phones.append(digits)

    tg_links = list(set(re.findall(r"(?:https?://t\.me/|@)([a-zA-Z0-9_]{5,32})", text)))
    tg_links = [u for u in tg_links if u.lower() not in ["share", "joinchat", "s", "addstickers", "gmail", "mail", "yandex"]]

    wa_links = list(set(re.findall(r"https?://(?:wa\.me|api\.whatsapp\.com/send\?phone=)(\d{10,15})", text)))

    return {
        "phones": phones[:2],
        "tg": tg_links[:2],
        "wa": wa_links[:2],
        "emails": emails[:2]
    }

def _is_competitor(text):
    t = text.lower()
    return any(bad in t for bad in COMPETITOR_STOP)

def _build_client_pitch(company_name, niche_hint):
    t = (company_name + " " + niche_hint).lower()
    if any(w in t for w in ["дизайн", "интерьер", "ремонт", "застройщ", "недвижим", "estate", "design"]):
        return (
            f"Здравствуйте! Коллеги из «{company_name}», мы — производственный ЧПУ-цех DEKOR-KRD в Краснодаре "
            f"(стол 2000×4000 мм, работаем без выходных). Изготавливаем для ваших проектов 3D-панели из МДФ и массива, "
            f"изделия из искусственного камня и акрила, а также фасадные кассеты из АКП. Будем рады сотрудничеству — "
            f"наши работы и расчёт стоимости: https://dekor-23.ru"
        )
    if any(w in t for w in ["авто", "отель", "гостиниц", "мед", "клиник", "стоматолог", "фитнес", "car", "hotel", "clinic"]):
        return (
            f"Здравствуйте! Пишу для руководства «{company_name}». Мы — производственный цех DEKOR-KRD в Краснодаре: "
            f"изготавливаем под ключ фасадные вывески, объёмные световые буквы, входные группы и облицовку фасадов "
            f"композитом (АКП) без выходных. Сделаем бесплатный расчёт под ваш объект — примеры работ на сайте: https://dekor-23.ru"
        )
    return (
        f"Здравствуйте! Пишу для руководства «{company_name}». Мы — производственный цех DEKOR-KRD в Краснодаре: "
        f"изготавливаем яркие фасадные вывески, объёмные буквы, интерьерные логотипы, таблички и декор на собственном "
        f"ЧПУ-оборудовании без посредников и без выходных. Если планируете обновление вывески или интерьера — "
        f"посмотрите наши работы и расчёт цены на https://dekor-23.ru"
    )

def _collect_from_osm(seen, leads):
    # Прикубанский и Центральный округа Краснодара
    overpass_query = """
    [out:json][timeout:25];
    (
      node["shop"~"beauty|hairdresser|clothes|florist|bakery"](45.01,38.92,45.13,39.08);
      node["amenity"~"cafe|restaurant|dentist|clinic"](45.01,38.92,45.13,39.08);
      node["leisure"="fitness_centre"](45.01,38.92,45.13,39.08);
      node["office"~"estate_agent|interior_design"](45.01,38.92,45.13,39.08);
    );
    out body 180;
    """
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]
    elements = []
    for ep in endpoints:
        try:
            data = urllib.parse.urlencode({"data": overpass_query}).encode("utf-8")
            req = urllib.request.Request(ep, data=data, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw_json = json.loads(resp.read().decode("utf-8", errors="ignore"))
            elements = raw_json.get("elements", [])
            if elements:
                print(f"[B2B-Охотник OSM] Найдено заведений в Краснодаре: {len(elements)}")
                break
        except Exception as e:
            print(f"[B2B-Охотник OSM] Ошибка узла {ep}: {e}")

    random.shuffle(elements)
    for el in elements:
        if len(leads) >= MAX_LEADS_PER_RUN:
            break
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("name:ru")
        if not name or _is_competitor(name):
            continue
        osm_key = f"osm_client_{el.get('type')}_{el.get('id')}"
        if osm_key in seen:
            continue

        website = tags.get("website") or tags.get("contact:website") or tags.get("url") or ""
        phone = tags.get("phone") or tags.get("contact:phone") or ""
        tg = tags.get("contact:telegram") or ""
        wa = tags.get("contact:whatsapp") or ""
        email = tags.get("email") or tags.get("contact:email") or ""

        raw_bundle = f"{name} | {phone} | {tg} | {wa} | {email} | {website}"

        if website and website.startswith("http") and "vk.com" not in website and "instagram" not in website:
            try:
                req = urllib.request.Request(website, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=7) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                raw_bundle += "\n" + html
            except Exception:
                pass

        contacts = _extract_contacts(raw_bundle)
        # Берем ТОЛЬКО тех, у кого есть реальный телефон/WhatsApp или публичный @username (без платных звёзд)
        if not (contacts["phones"] or contacts["wa"] or contacts["tg"]):
            continue

        seen.add(osm_key)
        cat_code = tags.get("shop") or tags.get("amenity") or tags.get("leisure") or tags.get("office") or "business"
        niche = OSM_CLIENT_CATEGORIES.get(cat_code, "Коммерческий объект Краснодара (вывеска, интерьер, декор)")
        pitch = _build_client_pitch(name, niche)

        leads.append({
            "title": name,
            "url": website if website.startswith("http") else "https://2gis.ru/krasnodar/search/" + urllib.parse.quote(name),
            "niche": niche,
            "contacts": contacts,
            "pitch": pitch
        })

def _collect_from_telegram_clients(seen, leads):
    if len(leads) >= MAX_LEADS_PER_RUN:
        return
    api_id = os.environ.get("TG_API_ID") or ""
    api_hash = os.environ.get("TG_API_HASH") or ""
    session_str = (os.environ.get("TG_SESSION") or "").strip()
    if not (api_id and api_hash and session_str):
        return

    try:
        from telethon.sync import TelegramClient
        from telethon.sessions import StringSession
        from telethon.tl.functions.contacts import SearchRequest
        from telethon.tl.functions.channels import GetFullChannelRequest

        queries = random.sample(TG_CLIENT_QUERIES, k=min(3, len(TG_CLIENT_QUERIES)))
        with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
            for q in queries:
                if len(leads) >= MAX_LEADS_PER_RUN:
                    break
                res = client(SearchRequest(q=q, limit=15))
                chats = getattr(res, "chats", [])
                random.shuffle(chats)
                for ch in chats:
                    if len(leads) >= MAX_LEADS_PER_RUN:
                        break
                    ch_key = f"tg_client_{ch.id}"
                    if ch_key in seen:
                        continue
                    title = getattr(ch, "title", "") or ""
                    username = getattr(ch, "username", None)
                    if not title or _is_competitor(title):
                        continue
                    if any(bad in title.lower() for bad in ["новости", "чп", "дтп", "знакомств", "работа", "ваканс", "барахолк"]):
                        continue
                    try:
                        full = client(GetFullChannelRequest(channel=ch))
                        about = getattr(full.full_chat, "about", "") or ""
                    except Exception:
                        about = ""

                    if _is_competitor(about):
                        continue

                    contacts = _extract_contacts(about)
                    # Отбрасываем тех, у кого нет телефона/WhatsApp в описании (чтобы не упираться в платные звёзды ЛС канала)
                    if not (contacts["phones"] or contacts["wa"]):
                        continue

                    seen.add(ch_key)
                    pitch = _build_client_pitch(title, q)

                    leads.append({
                        "title": title,
                        "url": f"https://t.me/{username}" if username else f"https://t.me/c/{str(ch.id).replace('-100', '')}/1",
                        "niche": f"Потенциальный заказчик ({q})",
                        "contacts": contacts,
                        "pitch": pitch
                    })
                    time.sleep(1.5)
                time.sleep(1.0)
    except Exception as e:
        print(f"[B2B-Охотник TG] Ошибка поиска заказчиков: {e}")

def run_b2b_hunter(seen):
    print("=== Запуск B2B-Охотника за конечными заказчиками (DEKOR-KRD) ===")
    leads = []
    _collect_from_osm(seen, leads)
    _collect_from_telegram_clients(seen, leads)
    print(f"[B2B-Охотник] Найдено реальных заказчиков с открытыми контактами: {len(leads)}")
    return leads
