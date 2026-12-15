import os
import re
import time
import random
import urllib.parse
import urllib.request
from analyzer import _get_client_and_model, clean_text

B2B_SEARCH_QUERIES = [
    "наружная реклама производство краснодар",
    "изготовление вывесок краснодар",
    "монтаж вентилируемых фасадов краснодар",
    "облицовка композитом краснодар",
    "мебельное производство на заказ краснодар",
    "дизайн студия интерьера краснодар",
    "строительная компания отделка коммерческих помещений краснодар",
    "корпоративные подарки сувениры краснодар",
    "выставочные стенды производство краснодар",
    "оформление входных групп краснодар"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

MAX_NEW_LEADS_PER_RUN = 3

def _extract_contacts(html_text):
    emails = list(set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html_text)))
    emails = [e for e in emails if not any(bad in e.lower() for bad in ["sentry", "example", "wix", "png", "jpg", "webp", "domain"])]
    
    phones_raw = re.findall(r"(?:\+7|8)[\s\-\(]*\d{3}[\s\-\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}", html_text)
    phones = []
    for p in phones_raw:
        digits = re.sub(r"\D", "", p)
        if len(digits) == 11:
            if digits.startswith("8"):
                digits = "7" + digits[1:]
            if digits not in phones:
                phones.append(digits)

    tg_links = list(set(re.findall(r"https?://t\.me/([a-zA-Z0-9_]{4,32})", html_text)))
    tg_links = [u for u in tg_links if u.lower() not in ["share", "joinchat", "s", "addstickers"]]

    wa_links = list(set(re.findall(r"https?://(?:wa\.me|api\.whatsapp\.com/send\?phone=)(\d{10,15})", html_text)))

    return {
        "phones": phones[:2],
        "tg": tg_links[:2],
        "wa": wa_links[:2],
        "emails": emails[:2]
    }

def _search_duckduckgo(query):
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers=HEADERS)
    results = []
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.DOTALL)
        for href, title_raw in links:
            if "uddg=" in href:
                parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                real_url = parsed.get("uddg", [""])[0]
            else:
                real_url = href
            if not real_url.startswith("http"):
                continue
            domain = urllib.parse.urlparse(real_url).netloc.lower()
            if any(skip in domain for skip in ["avito.", "2gis.", "yandex.", "vk.com", "youtube.", "profi.ru", "hh.ru", "zoon.", "yell.", "fl.ru", "habr."]):
                continue
            results.append((clean_text(title_raw), real_url))
    except Exception as e:
        print(f"[B2B-Охотник] Ошибка поиска '{query}': {e}")
    return results

def _analyze_company_with_ai(company_title, url, page_text):
    client, model_name = _get_client_and_model()
    if not client or not model_name:
        return None
    prompt = (
        "Ты — B2B-менеджер по развитию производственного цеха «DEKOR-KRD» в Краснодаре (ЧПУ-фрезеровка и раскрой АКП от 50 ₽/м.п., ПВХ, акрил, фанера, МДФ, поле 2000×4000 мм, 3D-фасады, вывески, VIP-подарки из дерева/латуни/камня, работаем без выходных).\n"
        "Проанализируй текст с сайта найденной компании из Краснодара.\n"
        "1) Подходит ли эта компания как потенциальный B2B-клиент или подрядчик для нашего цеха? (Например: рекламное агентство, фасадчики, строители, дизайнеры, мебельщики, организаторы мероприятий).\n"
        "2) Если ДА — напиши короткое, живое, нешаблонное сообщение для отправки им в WhatsApp или Telegram (3-4 предложения): покажи, что мы изучили их профиль, предложи сотрудничество на субподряде или срочный раскрой/фрезеровку в Краснодаре без выходных по цене от 50 ₽/м.п., без воды.\n"
        "Ответь СТРОГО в формате JSON:\n"
        '{"is_target": true/false, "niche": "краткая ниша компании", "pitch": "готовое сообщение для отправки клиенту"}\n\n'
        f"Название/Заголовок: {company_title}\nСайт: {url}\nТекст сайта:\n{page_text[:2500]}"
    )
    try:
        resp = client.models.generate_content(model=model_name, contents=prompt)
        ans = (resp.text or "").strip().replace("```json", "").replace("```", "").strip()
        import json
        m = re.search(r"\{.*\}", ans, re.DOTALL)
        return json.loads(m.group(0) if m else ans)
    except Exception as e:
        print(f"[B2B-Охотник] Ошибка ИИ при анализе {url}: {e}")
        return None

def run_b2b_hunter(seen):
    print("=== Запуск B2B-Охотника за клиентами (DEKOR-KRD) ===")
    leads = []
    queries = random.sample(B2B_SEARCH_QUERIES, k=min(3, len(B2B_SEARCH_QUERIES)))

    for q in queries:
        if len(leads) >= MAX_NEW_LEADS_PER_RUN:
            break
        candidates = _search_duckduckgo(q)
        random.shuffle(candidates)

        for title, url in candidates[:5]:
            if len(leads) >= MAX_NEW_LEADS_PER_RUN:
                break
            domain_key = "b2b_" + urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
            if domain_key in seen:
                continue
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=12) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                plain = clean_text(html)
                if len(plain) < 200:
                    continue
                contacts = _extract_contacts(html)
                if not (contacts["phones"] or contacts["tg"] or contacts["wa"]):
                    continue

                seen.add(domain_key)
                ai_data = _analyze_company_with_ai(title, url, plain)
                if not ai_data or not ai_data.get("is_target"):
                    continue

                niche = ai_data.get("niche", "B2B-компания")
                pitch = ai_data.get("pitch", "")

                leads.append({
                    "title": title[:100],
                    "url": url,
                    "niche": niche,
                    "contacts": contacts,
                    "pitch": pitch
                })
                time.sleep(3.5)
            except Exception:
                continue
        time.sleep(2.0)

    print(f"[B2B-Охотник] Найдено новых потенциальных клиентов: {len(leads)}")
    return leads
