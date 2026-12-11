import os
import time
import json
import urllib.request
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category

VK_TOKEN = os.environ.get("VK_TOKEN") or ""
MAX_AGE_HOURS = 48

# Полная сетка городов Краснодарского края
LOCAL_QUERIES = [
    "фрезеровка Краснодар",
    "ЧПУ Краснодар",
    "раскрой Краснодар",
    "композит Краснодар",
    "АКП Краснодар",
    "алюкобонд Краснодар",
    "акрил Краснодар",
    "ПВХ Краснодар",
    "вывеска Краснодар",
    "фасадные кассеты Краснодар",
    "вентфасад Краснодар",
    "искусственный камень Краснодар",
    "посоветуйте рекламщиков Краснодар",
    "фрезеровка Сочи",
    "композит Сочи",
    "вывеска Сочи",
    "фрезеровка Новороссийск",
    "вывеска Новороссийск",
    "фрезеровка Анапа",
    "фрезеровка Геленджик",
    "фрезеровка Армавир",
    "реклама Краснодарский край",
    "ЧПУ Кубань"
]

REMOTE_QUERIES = [
    "проектирование кассет",
    "полигональные кассеты",
    "развертка кассет",
    "КМД вентфасад",
    "3D фасадные кассеты"
]

def run_vk_scout(seen):
    if not VK_TOKEN:
        print("[Разведчик 2 - VK] Пропущен: не задан VK_TOKEN")
        return []

    found = []
    now_ts = int(time.time())
    min_ts = now_ts - MAX_AGE_HOURS * 3600
    vk_api_host = ".".join(["api", "vk", "com"])
    vk_web_host = ".".join(["vk", "com"])
    vk_api = f"https://{vk_api_host}/method/newsfeed.search"

    all_queries = [(q, "Краснодарский край") for q in LOCAL_QUERIES] + [(q, "РФ/СНГ/Удаленно") for q in REMOTE_QUERIES]

    for q, region_tag in all_queries:
        params = urllib.parse.urlencode({
            "q": q,
            "count": 30,
            "start_time": min_ts,
            "access_token": VK_TOKEN,
            "v": "5.199"
        })
        try:
            req = urllib.request.Request(f"{vk_api}?{params}")
            raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
            data = json.loads(raw)
        except Exception as e:
            print(f"[Разведчик 2 - VK] Ошибка запроса '{q}': {e}")
            continue

        if "error" in data:
            print(f"[Разведчик 2 - VK] API Error: {data['error'].get('error_msg')}")
            break

        items = data.get("response", {}).get("items", [])
        for item in items:
            owner_id = item.get("owner_id")
            post_id = item.get("id")
            text = item.get("text", "")
            if not owner_id or not post_id or not text:
                continue

            link = f"https://{vk_web_host}/wall{owner_id}_{post_id}"
            if link in seen:
                continue

            cleaned = clean_text(text)
            if is_relevant(cleaned):
                seen.add(link)
                cat = detect_category(cleaned)
                found.append((f"{cat}\n📍 Источник: ВКонтакте ({region_tag})", link, cleaned[:500]))

        time.sleep(0.35)

    print(f"[Разведчик 2 - VK] Проверено запросов по краю: {len(all_queries)}, найдено: {len(found)}")
    return found
