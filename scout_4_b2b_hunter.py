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
    "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

TG_B2B_QUERIES = [
    "наружная реклама краснодар",
    "вывески краснодар",
    "мебель на заказ краснодар",
    "дизайн интерьера краснодар",
    "ремонт отделка краснодар",
    "фасады краснодар",
    "типография краснодар",
    "полиграфия краснодар",
    "строительство краснодар",
    "подарки сувениры краснодар"
]

MAX_LEADS_PER_RUN = 6

NICHE_LABELS = {
    "advertising": "Рекламное агентство (нужен раскрой ПВХ, акрила, АКП и вывесок)",
    "architect": "Архитектурное бюро (нужны 3D-фасады, макеты и кассеты АКП)",
    "company": "Коммерческая/строительная компания Краснодара",
    "construction": "Строительно-монтажная компания (вентфасады, входные группы)",
    "design": "Студия дизайна (декоративные панели, резка МДФ, акрила, камня)",
    "interior_design": "Дизайн интерьеров (3D-панели, перегородки, столешницы)",
    "carpenter": "Столярный цех / мастерская (3D-фрезеровка массива и МДФ)",
    "joiner": "Столярное производство (раскрой и сложная фрезеровка)",
    "signmaker": "Изготовление вывесок (раскрой композита, акрила и ПВХ на субподряде)",
    "furniture": "Мебельное производство (фрезеровка фасадов МДФ и раскрой)",
    "copyshop": "Типография / полиграфия (постпечатная резка пластиков и табличек)",
    "interior_decoration": "Салон декора и отделки (декоративные панели и элементы)",
    "gift": "Магазин подарков и сувениров (гравировка и VIP-изделия из дерева/латуни)"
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

def _build_smart_pitch(company_name, niche_code, extra_text=""):
    t = (company_name + " " + niche_code + " " + extra_text).lower()
    if any(w in t for w in ["реклам", "вывеск", "типограф", "полиграф", "advertising", "signmaker", "copyshop"]):
        return (
            f"Здравствуйте! Коллеги из «{company_name}», мы — производственный ЧПУ-цех DEKOR-KRD в Краснодаре "
            f"(рабочее поле 2000×4000 мм, работаем без выходных). Предлагаем выгодный субподряд по раскрою и пазовке АКП "
            f"(от 50 ₽/м.п.), резке ПВХ, акрила, оргстекла и композита под вывески и входные группы. Готовы оперативно "
            f"подстраховать ваше производство в пиковые нагрузки — прислать прайс для рекламщиков?"
        )
    if any(w in t for w in ["фасад", "строй", "ремонт", "отделк", "архитект", "construction", "architect"]):
        return (
            f"Здравствуйте! Коллеги из «{company_name}», цех DEKOR-KRD (Краснодар) предлагает услуги ЧПУ-фрезеровки и пазовки "
            f"алюминиевых композитных панелей (АКП от 50 ₽/м.п.), изготовление фасадных кассет и 3D-фасадов на столе 2000×4000 мм. "
            f"Работаем без выходных, точно в срок по вашим чертежам DXF/DWG. Будем рады рассчитать текущий объект!"
        )
    if any(w in t for w in ["мебел", "столяр", "дизайн", "интерьер", "furniture", "carpenter", "joiner", "design"]):
        return (
            f"Здравствуйте! Коллеги из «{company_name}», производственный цех DEKOR-KRD в Краснодаре (ЧПУ-станок 2000×4000 мм) "
            f"предлагает сотрудничество по 3D-фрезеровке МДФ, фасадов, массива, резке фанеры, акрила и искусственного камня. "
            f"Работаем без выходных, строго соблюдаем сроки и геометрия реза. Можем обсудить условия для постоянных партнёров?"
        )
    if any(w in t for w in ["подар", "сувенир", "гравиров", "gift"]):
        return (
            f"Здравствуйте! Коллеги из «{company_name}», производство DEKOR-KRD в Краснодаре изготавливает эксклюзивные "
            f"подарки и наградную продукцию с 3D-фрезеровкой и гравировкой из массива дерева, латуни, дюрали, искусственного камня "
            f"и акрила. Будем рады предложить оптовые условия и каталог наших изделий!"
        )
    return (
        f"Здравствуйте! Коллеги из «{company_name}», мы — производственный ЧПУ-цех DEKOR-KRD в Краснодаре "
        f"(стол 2000×4000 мм, работаем без выходных). Выполняем раскрой и пазовку АКП (от 50 ₽/м.п.), резку ПВХ, акрила, "
        f"фанеры и МДФ, изготовление 3D-фасадов и вывесок. Будем рады сотрудничеству и готовы быстро рассчитать ваш заказ!"
    )

def _collect_from_osm(seen, leads):
    overpass_query = """
    [out:json][timeout:25];
    (
      node["office"~"advertising|architect|company|construction|design|interior_design"](44.97,38.88,45.14,39.12);
      way["office"~"advertising|architect|company|construction|design|interior_design"](44.97,38.88,45.14,39.12);
      node["craft"~"carpenter|joiner|signmaker|furniture"](44.97,38.88,45.14,39.12);
      node["shop"~"copyshop|furniture|interior_decoration|gift"](44.97,38.88,45.14,39.12);
    );
    out body 150;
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
                print(f"[B2B-Охотник OSM] Получено организаций в Краснодаре: {len(elements)}")
                break
        except Exception as e:
            print(f"[B2B-Охотник OSM] Ошибка узла {ep}: {e}")

    random.shuffle(elements)
    for el in elements:
        if len(leads) >= MAX_LEADS_PER_RUN:
            break
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("name:ru")
        if not name:
            continue
        osm_key = f"osm_{el.get('type')}_{el.get('id')}"
        if osm_key in seen:
            continue

        website = tags.get("website") or tags.get("contact:website") or tags.get("url") or ""
        phone = tags.get("phone") or tags.get("contact:phone") or ""
        tg = tags.get("contact:telegram") or ""
        wa = tags.get("contact:whatsapp") or ""
        email = tags.get("email") or tags.get("contact:email") or ""

        raw_bundle = f"{name} | {phone} | {tg} | {wa} | {email} | {website}"
        page_text = ""

        if website and website.startswith("http"):
            try:
                req = urllib.request.Request(website, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=8) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                raw_bundle += "\n" + html
                page_text = clean_text(html)[:600]
            except Exception:
                pass

        contacts = _extract_contacts(raw_bundle)
        if not (contacts["phones"] or contacts["tg"] or contacts["wa"]):
            continue

        seen.add(osm_key)
        raw_tag = tags.get("office") or tags.get("craft") or tags.get("shop") or "company"
        niche = NICHE_LABELS.get(raw_tag, "B2B-организация Краснодара")
        pitch = _build_smart_pitch(name, raw_tag, page_text)

        leads.append({
            "title": name,
            "url": website if website.startswith("http") else "https://2gis.ru/krasnodar/search/" + urllib.parse.quote(name),
            "niche": niche,
            "contacts": contacts,
            "pitch": pitch
        })

def _collect_from_telegram_search(seen, leads):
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

        queries = random.sample(TG_B2B_QUERIES, k=min(3, len(TG_B2B_QUERIES)))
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
                    ch_key = f"tg_b2b_{ch.id}"
                    if ch_key in seen:
                        continue
                    title = getattr(ch, "title", "") or ""
                    username = getattr(ch, "username", None)
                    if not title or any(bad in title.lower() for bad in ["новости", "чп", "дтп", "знакомств", "работа", "ваканс", "барахолк"]):
                        continue
                    try:
                        full = client(GetFullChannelRequest(channel=ch))
                        about = getattr(full.full_chat, "about", "") or ""
                    except Exception:
                        about = ""

                    contacts = _extract_contacts(about)
                    if not (contacts["phones"] or contacts["tg"] or contacts["wa"]):
                        continue

                    seen.add(ch_key)
                    pitch = _build_smart_pitch(title, q, about)

                    leads.append({
                        "title": title,
                        "url": f"https://t.me/{username}" if username else f"https://t.me/c/{str(ch.id).replace('-100', '')}/1",
                        "niche": f"Telegram-канал бизнеса ({q})",
                        "contacts": contacts,
                        "pitch": pitch
                    })
                    time.sleep(1.5)
                time.sleep(1.0)
    except Exception as e:
        print(f"[B2B-Охотник TG] Ошибка глобального поиска: {e}")

def run_b2b_hunter(seen):
    print("=== Запуск B2B-Охотника за клиентами (DEKOR-KRD) ===")
    leads = []
    _collect_from_osm(seen, leads)
    _collect_from_telegram_search(seen, leads)
    print(f"[B2B-Охотник] Найдено новых потенциальных клиентов: {len(leads)}")
    return leads
