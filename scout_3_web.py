import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.5"
}

RSS_FEEDS = [
    ("Форум CNC-Club (Все новые темы)", ["https://cnc-club.ru/forum/feed.php", "https://www.cnc-club.ru/forum/feed.php"]),
    ("Форум CNC-Club (Новые сообщения)", ["https://cnc-club.ru/forum/feed.php?mode=posts", "https://www.cnc-club.ru/forum/feed.php?mode=posts"]),
    ("FL.ru (Заказы: Архитектура и инжиниринг)", ["https://www.fl.ru/rss/all.xml?category=14"]),
]

WEB_SEARCH_QUERIES = [
    '"ищу" "фрезеровка" краснодар',
    '"нужен раскрой" фанеры OR пвх OR композита краснодар',
    '"кто режет" OR "где вырезать" фанеру OR акрил краснодар',
    '"фрезеровка композита" OR "фасадные кассеты" подрядчик краснодар',
    '"посуда из дерева" "для ресторана" OR "оптом" заказать',
    '"доски для подачи" OR "доски для стейков" с логотипом заказать',
    'site:youdo.com/krasnodar фрезеровка OR раскрой OR лазерная резка',
    'site:mastergrad.com краснодар чпу OR фрезеровка OR фасад',
]

ATOM_NS = "{http://www.w3.org/2005/Atom}"


def _fetch_text(url, timeout=25, retries=2):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
            return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)
        except Exception as e:
            last_err = e
            if attempt < retries - 1:
                time.sleep(2.0)
    raise last_err


def _parse_rss(source_name, urls, seen, found):
    checked = 0
    xml_data = None
    last_err = None

    for url in urls:
        try:
            data = _fetch_text(url, timeout=25, retries=2)
            if "<html" in data[:350].lower():
                last_err = RuntimeError("сайт вернул HTML вместо RSS")
                continue
            xml_data = data
            break
        except Exception as e:
            last_err = e

    if not xml_data:
        print(f"[Разведчик 3 - RSS] {source_name}: временно недоступен ({last_err})")
        return 0

    try:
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

            full_text = f"[{source_name}] {title}. {desc}"
            txt_hash = get_text_fingerprint(full_text)
            if txt_hash and txt_hash in seen:
                seen.add(link)
                continue

            checked += 1
            if is_relevant(full_text):
                seen.add(link)
                if txt_hash:
                    seen.add(txt_hash)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: {source_name}", link, f"{title}\n{desc}"[:500]))
    except Exception as e:
        print(f"[Разведчик 3 - RSS] {source_name} ошибка разбора XML: {e}")

    return checked


def _search_duckduckgo_fresh(query, seen, found):
    checked = 0
    encoded_q = urllib.parse.quote(query)
    url = f"https://html.duckduckgo.com/html/?q={encoded_q}&df=w"
    try:
        html_text = _fetch_text(url, timeout=20, retries=1)
        blocks = re.findall(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
            html_text,
            re.S
        )
        for raw_link, raw_title, raw_snip in blocks[:8]:
            link = urllib.parse.unquote(raw_link)
            if "uddg=" in link:
                m = re.search(r"uddg=([^&]+)", link)
                if m:
                    link = urllib.parse.unquote(m.group(1))
            if not link.startswith("http") or link in seen:
                continue

            title = clean_text(raw_title)
            snip = clean_text(raw_snip)
            full_text = f"[Веб-поиск: {query}] {title}. {snip}"
            txt_hash = get_text_fingerprint(full_text)
            if txt_hash and txt_hash in seen:
                seen.add(link)
                continue

            checked += 1
            if is_relevant(full_text):
                seen.add(link)
                if txt_hash:
                    seen.add(txt_hash)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: Свежий веб-поиск", link, f"{title}\n{snip}"[:500]))
    except Exception as e:
        print(f"[Разведчик 3 - Web] Поиск '{query}': {e}")
    return checked


def run_web_scout(seen):
    found = []
    total_checked = 0
    for name, urls in RSS_FEEDS:
        total_checked += _parse_rss(name, urls, seen, found)
        time.sleep(1.0)

    for q in WEB_SEARCH_QUERIES:
        total_checked += _search_duckduckgo_fresh(q, seen, found)
        time.sleep(1.5)

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {total_checked} | Найдено: {len(found)}")
    return found
