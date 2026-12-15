import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

RSS_FEEDS = [
    ("Хабр Фриланс (Задачи)", "https://freelance.habr.com/tasks.rss"),
    ("Форум CNC-Club (Услуги и заказы)", "https://cnc-club.ru/forum/feed.php?f=39"),
]

ATOM_NS = "{http://www.w3.org/2005/Atom}"

def _fetch_text(url, timeout=15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
    # Удаляем недопустимые в XML управляющие символы
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)

def _parse_rss(source_name, url, seen, found):
    checked = 0
    try:
        xml_data = _fetch_text(url)
        if "<html" in xml_data[:300].lower():
            print(f"[Разведчик 3 - RSS] {source_name}: сайт вернул HTML вместо RSS (возможно, защита от ботов)")
            return 0
        root = ET.fromstring(xml_data)
        entries = root.findall(".//item") or root.findall(f".//{ATOM_NS}entry")
        for item in entries:
            title = clean_text(item.findtext("title") or item.findtext(f"{ATOM_NS}title") or "")
            link = (item.findtext("link") or "").strip()
            if not link:
                link_el = item.find(f"{ATOM_NS}link")
                if link_el is not None:
                    link = link_el.attrib.get("href", "").strip()
            desc = clean_text(
                item.findtext("description")
                or item.findtext(f"{ATOM_NS}summary")
                or item.findtext(f"{ATOM_NS}content")
                or ""
            )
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

def run_web_scout(seen):
    found = []
    total_checked = 0
    for name, url in RSS_FEEDS:
        total_checked += _parse_rss(name, url, seen, found)
        time.sleep(1.0)
    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {total_checked} | Найдено: {len(found)}")
    return found
