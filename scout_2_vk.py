import os
import time
import json
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint
from proxy_helper import fetch_url_smart

try:
    from filter_config import VK_SEARCH_QUERIES
except ImportError:
    VK_SEARCH_QUERIES = []

VK_TOKEN = (os.environ.get("VK_TOKEN") or "").strip()
MAX_AGE_HOURS = 120

BASE_LOCAL_QUERIES = [
    "ищу фрезеровку Краснодар",
    "кто фрезерует Краснодар",
    "фрезеровка ЧПУ Краснодар",
    "раскрой фанеры Краснодар",
    "раскрой композита Краснодар",
    "фрезеровка АКП Краснодар",
    "резка пластика Краснодар",
    "резка акрила Краснодар",
    "кто делает вывески Краснодар",
    "заказать вывеску Краснодар",
    "объемные буквы заказать Краснодар",
    "столешница искусственный камень Краснодар",
    "вентфасад подрядчик Краснодар",
    "фасадные кассеты изготовление Краснодар",
    "доски для подачи Краснодар",
    "доски для стейков Краснодар",
    "посуда из дерева для ресторанов",
    "менажницы на заказ Краснодар",
    "шашлычный поднос на заказ",
    "гравировка логотипа на досках",
    "вывеска заказать Сочи",
    "фрезеровка ЧПУ Сочи",
    "вывеска заказать Новороссийск",
    "фрезеровка ЧПУ Новороссийск",
    "вывеска заказать Анапа"
]

LOCAL_QUERIES = list(dict.fromkeys(BASE_LOCAL_QUERIES + VK_SEARCH_QUERIES))

REMOTE_QUERIES = [
    "ищу проектировщика кассет",
    "развертка фасадных кассет",
    "изготовление фасадных кассет",
    "полигональные кассеты заказать",
    "3D кассеты фасад заказать"
]

GROUP_DEMAND_MARKERS = [
    "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "хочу купить",
    "посоветуйте", "подскажите", "кто делает", "кто сделает",
    "кто режет", "кто фрезерует", "кто гравирует", "требуется подрядчик",
    "где заказать", "где раскроить", "где вырезать", "где сделать", "просчитать заказ"
]


def run_vk_scout(seen):
    if not VK_TOKEN:
        print("[Разведчик 2 - VK] Пропущен: не задан VK_TOKEN")
        return []

    found = []
    total_posts_checked = 0
    now_ts = int(time.time())
    min_ts = now_ts - MAX_AGE_HOURS * 3600
    vk_api = "https://api.vk.com/method/newsfeed.search"

    all_queries = [(q, "Краснодарский край") for q in LOCAL_QUERIES] + [(q, "РФ/Удаленно") for q in REMOTE_QUERIES]
    consecutive_net_errors = 0

    for q, region_tag in all_queries:
        params = urllib.parse.urlencode({
            "q": q,
            "count": 40,
            "start_time": min_ts,
            "access_token": VK_TOKEN,
            "v": "5.199"
        })
        try:
            raw = fetch_url_smart(f"{vk_api}?{params}", timeout=12.0, try_proxy=True)
            data = json.loads(raw)
            consecutive_net_errors = 0
        except Exception as e:
            consecutive_net_errors += 1
            if consecutive_net_errors <= 2:
                print(f"[Разведчик 2 - VK] Ошибка запроса '{q}': {e}")
            if consecutive_net_errors >= 4:
                print("[Разведчик 2 - VK] Сеть/прокси недоступны, прерываю цикл VK.")
                break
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

            link = f"https://vk.com/wall{owner_id}_{post_id}"
            if link in seen:
                continue

            cleaned = clean_text(text)
            txt_hash = get_text_fingerprint(cleaned)
            if txt_hash and txt_hash in seen:
                seen.add(link)
                continue

            if is_relevant(cleaned):
                seen.add(link)
                if txt_hash:
                    seen.add(txt_hash)
                cat = detect_category(cleaned)
                found.append(f"{cat}\n📍 Источник: ВКонтакте ({region_tag})\n🔗 {link}\n\n{cleaned[:550]}")

        time.sleep(0.35)

    print(f"[Разведчик 2 - VK] Запросов: {len(all_queries)} | Просмотрено постов: {total_posts_checked} | Найдено: {len(found)}")
    return found
