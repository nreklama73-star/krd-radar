import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint
from proxy_helper import fetch_url_smart

WEB_QUERIES = [
    "ищу фрезеровку краснодар",
    "раскрой композита краснодар",
    "фрезеровка акп краснодар",
    "изготовление вывески краснодар",
    "фасадные кассеты краснодар",
    "доски для стейков заказать оптом",
    "посуда из дерева для ресторана заказать"
]

SITES_FILTER = "(site:youdo.com OR site:avito.ru OR site:profi.ru OR site:mastergrad.com OR site:vk.com)"


def _parse_ddg_html(html_text):
    items = []
    results = re.findall(
        r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?<a[^>]+class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>',
        html_text,
        re.DOTALL
    )
    for raw_link, raw_title, raw_desc in results[:8]:
        title = clean_text(re.sub(r'<[^>]+>', ' ', raw_title))
        desc = clean_text(re.sub(r'<[^>]+>', ' ', raw_desc))
        link = raw_link
        if "uddg=" in raw_link:
            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(raw_link).query)
            link = parsed.get("uddg", [raw_link])[0]
        if link and link.startswith("http"):
            items.append((link, title, desc))
    return items


def _parse_bing_rss(xml_text):
    items = []
    try:
        root = ET.fromstring(xml_text)
        for item in root.findall(".//item")[:8]:
            title = clean_text(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_text(item.findtext("description") or "")
            if link and link.startswith("http"):
                items.append((link, title, desc))
    except Exception:
        pass
    return items


def _fetch_search_results(full_q):
    encoded_q = urllib.parse.quote_plus(full_q)

    # 1. Пробуем DuckDuckGo напрямую (без битых SSL-прокси)
    ddg_url = f"https://html.duckduckgo.com/html/?q={encoded_q}"
    try:
        html_text = fetch_url_smart(ddg_url, timeout=12.0, try_proxy=False)
        parsed = _parse_ddg_html(html_text)
        if parsed:
            return parsed
    except Exception:
        pass

    # 2. Резерв: Bing RSS (стабильно работает без прокси и не ломает SSL)
    bing_url = f"https://www.bing.com/search?q={encoded_q}&format=rss"
    try:
        rss_text = fetch_url_smart(bing_url, timeout=12.0, try_proxy=False)
        parsed = _parse_bing_rss(rss_text)
        if parsed:
            return parsed
    except Exception:
        pass

    # 3. Крайний резерв: DuckDuckGo через прокси
    html_text = fetch_url_smart(ddg_url, timeout=12.0, try_proxy=True)
    return _parse_ddg_html(html_text)


def run_web_scout(seen):
    found = []
    checked = 0

    for q in WEB_QUERIES:
        full_q = f"{q} {SITES_FILTER}"
        try:
            results = _fetch_search_results(full_q)
            for link, title, desc in results:
                if not link or link in seen:
                    continue

                checked += 1
                text = clean_text(f"{title}. {desc}")
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    seen.add(link)
                    continue

                if is_relevant(text):
                    seen.add(link)
                    if fp:
                        seen.add(fp)
                    cat = detect_category(text)
                    found.append((f"{cat}\n🌐 Веб-поиск («{q}»)", link, text[:500]))
            time.sleep(2.5)
        except Exception as e:
            print(f"[Разведчик 3 - Web] Ошибка поиска '{q}': {e}")
            time.sleep(1.5)
            continue

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {checked} | Найдено: {len(found)}")
    return found
