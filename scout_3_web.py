import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

RSS_FEEDS = [
    ("FL.ru (Все заказы)", "https://" + "www.fl.ru/rss/all.xml"),
    ("Freelance.ru (Заказы)", "https://" + "freelance.ru/rss/feed/list/s.all"),
    ("Weblancer (Заказы)", "https://" + "www.weblancer.net/rss/projects.xml"),
]

YANDEX_BLOGS_QUERIES = [
    "фрезеровка краснодар",
    "раскрой композита краснодар",
    "изготовление вывески краснодар",
    "объемные буквы краснодар",
    "подарок на заказ краснодар",
    "гравировка краснодар"
]

def _fetch_text(url, timeout=15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def _parse_rss(source_name, url, seen, found):
    checked = 0
    try:
        xml_data = _fetch_text(url)
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item"):
            title = clean_text(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_text(item.findtext("description") or "")
            if not link or link in seen:
                continue
            checked += 1
            full_text = f"[{source_name}] {title}. {desc}"
            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: {source_name}", link, f"{title}\n{desc}"[:500]))
    except Exception as e:
        print(f"[Разведчик 3 - RSS] {source_name} ошибка: {e}")
    return checked

def _search_yandex_rss(query, seen, found):
    checked = 0
    q_enc = urllib.parse.quote(query)
    url = "https://" + f"blogs.yandex.ru/search.rss?text={q_enc}"
    try:
        xml_data = _fetch_text(url)
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item"):
            title = clean_text(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_text(item.findtext("description") or "")
            if not link or link in seen:
                continue
            checked += 1
            full_text = f"[Пульс Сети / Посты] {title}. {desc}"
            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: Поиск по постам (Краснодар)", link, f"{title}\n{desc}"[:500]))
    except Exception as e:
        print(f"[Разведчик 3 - Посты] Ошибка '{query}': {e}")
    return checked

def run_web_scout(seen):
    found = []
    total_checked = 0

    for name, url in RSS_FEEDS:
        total_checked += _parse_rss(name, url, seen, found)
        time.sleep(1.0)

    for q in YANDEX_BLOGS_QUERIES:
        total_checked += _search_yandex_rss(q, seen, found)
        time.sleep(1.2)

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {total_checked} | Найдено: {len(found)}")
    return found
