import re
import time
import urllib.request
from analyzer import clean_text, is_relevant, detect_category

RSS_SOURCES = [
    ("FL.ru (Архитектура и 3D)", "https://fl.ru"),
    ("FL.ru (Инжиниринг и чертежи)", "https://fl.ru"),
    ("FL.ru (Дизайн и наружная реклама)", "https://fl.ru"),
    ("Weblancer (Все заказы)", "https://weblancer.net")
]

def run_web_scout(seen):
    found = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    }

    for source_name, rss_url in RSS_SOURCES:
        try:
            req = urllib.request.Request(rss_url, headers=headers)
            raw_html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"[Разведчик 3 - WEB] Ошибка загрузки ({source_name}): {e}")
            continue

        items = re.findall(r"<item>(.*?)</item>", raw_html, re.S | re.I)
        for item in items:
            title_m = re.search(r"<title>(.*?)</title>", item, re.S | re.I)
            link_m = re.search(r"<link>(.*?)</link>", item, re.S | re.I)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S | re.I)

            if not title_m or not link_m:
                continue

            link = clean_text(link_m.group(1)).replace("<![CDATA[", "").replace("]]>", "").strip()
            if not link or link in seen:
                continue

            title = clean_text(title_m.group(1).replace("<![CDATA[", "").replace("]]>", ""))
            desc = clean_text(desc_m.group(1).replace("<![CDATA[", "").replace("]]>", "")) if desc_m else ""
            full_text = f"{title}. {desc}"

            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: {source_name}", link, full_text[:500]))

        time.sleep(0.5)

    print(f"[Разведчик 3 - WEB] Проверено лент: {len(RSS_SOURCES)}, найдено: {len(found)}")
    return found
