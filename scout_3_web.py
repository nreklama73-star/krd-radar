import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category

# Только проверенные рабочие RSS-ленты бирж (без битых 404/410 ссылок)
RSS_FEEDS = [
    ("FL.ru (Все свежие проекты)", "https://www.fl.ru/rss/all.xml"),
    ("FL.ru (3D / Архитектура / Интерьер)", "https://www.fl.ru/rss/all.xml?category=3"),
    ("FL.ru (Инжиниринг / Чертежи / CAD)", "https://www.fl.ru/rss/all.xml?category=14"),
    ("FL.ru (Полиграфия / Наружная реклама)", "https://www.fl.ru/rss/all.xml?category=18"),
    ("YouDo (Строительство и ремонт)", "https://youdo.com/rss/tasks/remont-i-stroitelstvo/"),
    ("YouDo (Дизайн и реклама)", "https://youdo.com/rss/tasks/dizajn/")
]

def run_web_scout(seen):
    found = []
    total_items_checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }

    for source_name, feed_url in RSS_FEEDS:
        try:
            req = urllib.request.Request(feed_url, headers=headers)
            xml_bytes = urllib.request.urlopen(req, timeout=20).read()
            root = ET.fromstring(xml_bytes)
        except Exception as e:
            print(f"[Разведчик 3 - Биржи] Ошибка загрузки {source_name}: {e}")
            continue

        items = root.findall(".//item")
        for item in items[:100]:
            title_el = item.find("title")
            link_el = item.find("link")
            desc_el = item.find("description")

            title = clean_text(title_el.text) if (title_el is not None and title_el.text) else ""
            link = (link_el.text or "").strip() if link_el is not None else ""
            desc = clean_text(desc_el.text) if (desc_el is not None and desc_el.text) else ""

            if not link or link in seen:
                continue

            total_items_checked += 1
            full_text = f"{title}. {desc}"

            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: {source_name}", link, full_text[:500]))

        time.sleep(0.8)

    print(f"[Разведчик 3 - Биржи] Проверено заказов с бирж: {total_items_checked} | Найдено: {len(found)}")
    return found
