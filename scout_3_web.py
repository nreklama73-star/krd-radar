import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category

RSS_SOURCES = [
    ("FL.ru (Архитектура и 3D)", "https://fl.ru"),
    ("FL.ru (Инжиниринг и чертежи)", "https://fl.ru"),
    ("FL.ru (Дизайн и наружная реклама)", "https://fl.ru"),
    ("Freelance.ru (Все заказы)", "https://freelance.ru")
]

def run_web_scout(seen):
    found = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    }

    for source_name, rss_url in RSS_SOURCES:
        try:
            req = urllib.request.Request(rss_url, headers=headers)
            xml_data = urllib.request.urlopen(req, timeout=20).read()
            root = ET.fromstring(xml_data)
        except Exception as e:
            print(f"[Разведчик 3 - WEB] Ошибка RSS ({source_name}): {e}")
            continue

        for item in root.findall(".//item"):
            title_el = item.find("title")
            link_el = item.find("link")
            desc_el = item.find("description")

            if title_el is None or link_el is None:
                continue

            link = (link_el.text or "").strip()
            if not link or link in seen:
                continue

            title = clean_text(title_el.text or "")
            desc = clean_text(desc_el.text or "") if desc_el is not None else ""
            full_text = f"{title}. {desc}"

            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: {source_name}", link, full_text[:500]))

        time.sleep(0.5)

    print(f"[Разведчик 3 - WEB] Проверено RSS-лент: {len(RSS_SOURCES)}, найдено: {len(found)}")
    return found
