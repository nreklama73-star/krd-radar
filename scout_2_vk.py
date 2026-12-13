
import os
import time
import json
import urllib.request
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category

try:
    from filter_config import VK_SEARCH_QUERIES
except ImportError:
    VK_SEARCH_QUERIES = []

VK_TOKEN = os.environ.get("VK_TOKEN") or ""
MAX_AGE_HOURS = 120

BASE_LOCAL_QUERIES = [
    # ЧПУ, фасады, раскрой и вывески
    "ищу фрезеровку Краснодар",
    "кто фрезерует Краснодар",
    "фрезеровка ЧПУ Краснодар",
    "раскрой фанеры Краснодар",
    "раскрой композита Краснодар",
    "фрезеровка АКП Краснодар",
    "резка пластика Краснодар",
    "резка акрила Краснодар",
    "резка оргстекла Краснодар",
    "кто делает вывески Краснодар",
    "заказать вывеску Краснодар",
    "объемные буквы заказать Краснодар",
    "столешница искусственный камень Краснодар",
    "вентфасад подрядчик Краснодар",
    "фасадные кассеты изготовление Краснодар",

    # Живые запросы покупателей подарков (Краснодар)
    "нужен подарок Краснодар",
    "ищу подарок Краснодар",
    "хочу купить подарок Краснодар",
    "хочу купить оригинальный подарок Краснодар",
    "хочу купить подарочный набор Краснодар",
    "подарок на Новый год Краснодар",
    "оригинальный подарок Краснодар",
    "индивидуальный подарок Краснодар",
    "посоветуйте подарок Краснодар",
    "подарок на заказ Краснодар",
    "подарки из дерева Краснодар",
    "гравировка на подарках Краснодар",
    "где сделать гравировку Краснодар",

    # Побережье
    "вывеска заказать Сочи",
    "фрезеровка ЧПУ Сочи",
    "вывеска заказать Новороссийск",
    "фрезеровка ЧПУ Новороссийск",
    "вывеска заказать Анапа",
    "фрезеровка ЧПУ Анапа"
]

LOCAL_QUERIES = list(dict.fromkeys(BASE_LOCAL_QUERIES + VK_SEARCH_QUERIES))

REMOTE_QUERIES = [
    "ищу проектировщика кассет",
    "развертка фасадных кассет",
    "проектирование вентфасада КМД",
    "изготовление фасадных кассет",
    "полигональные кассеты заказать",
    "3D кассеты фасад заказать"
]

GROUP_DEMAND_MARKERS = [
    "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "хочу купить",
    "посоветуйте", "подскажите", "кто делает", "кто сделает",
    "кто режет", "кто фрезерует", "кто гравирует", "требуется подрядчик",
    "где заказать", "где раскроить", "где вырезать", "где сделать", "где купить", "просчитать заказ"
]

def run_vk_scout(seen):
    if not VK_TOKEN:
        print("[Разведчик 2 - VK] Пропущен: не задан VK_TOKEN")
        return []

    found = []
    total_posts_checked = 0
    now_ts = int(time.time())
    min_ts = now_ts - MAX_AGE_HOURS * 3600
    vk_api_host = ".".join(["api", "vk", "com"])
    vk_web_host = ".".join(["vk", "com"])
    vk_api = f"https://{vk_api_host}/method/newsfeed.search"

    all_queries = [(q, "Краснодарский край") for q in LOCAL_QUERIES] + [(q, "РФ/СНГ/Удаленно") for q in REMOTE_QUERIES]

    for q, region_tag in all_queries:
        params = urllib.parse.urlencode({
            "q": q,
            "count": 40,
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
        total_posts_checked += len(items)

        for item in items:
            owner_id = item.get("owner_id")
            post_id = item.get("id")
            text = item.get("text", "")
            if not owner_id or not post_id or not text:
                continue

            if owner_id < 0:
                t_low = text.lower()
                if not any(m in t_low for m in GROUP_DEMAND_MARKERS):
                    continue

            link = f"https://{vk_web_host}/wall{owner_id}_{post_id}"
            if link in seen:
                continue

            cleaned = clean_text(text)
            if is_relevant(cleaned):
                seen.add(link)
                cat = detect_category(cleaned)
                found.append((f"{cat}\n📍 Источник: ВКонтакте ({region_tag})", link, cleaned[:500]))

        time.sleep(0.4)

    print(f"[Разведчик 2 - VK] Запросов: {len(all_queries)} | Просмотрено постов: {total_posts_checked} | Найдено: {len(found)}")
    return found
