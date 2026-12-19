import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint

WEB_QUERIES = [
    "ищу фрезеровку краснодар",
    "раскрой композита краснодар",
    "фрезеровка акп краснодар",
    "раскрой фанеры пвх краснодар",
    "изготовление вывески краснодар",
    "фасадные кассеты краснодар",
    "доски для стейков заказать оптом",
    "посуда из дерева для ресторана заказать"
]

def run_web_scout(seen):
    found = []
    checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    }

    for q in WEB_QUERIES:
        encoded_q = urllib.parse.quote(f"{q} site:t.me OR site:vk.com OR site:youdo.com OR site:mastergrad.com")
        rss_url = f"https://www.bing.com/news/search?q={encoded_q}&format=rss"
        try:
            req = urllib.request.Request(rss_url, headers=headers)
            raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
            root = ET.fromstring(raw)
            for item in root.findall(".//item")[:10]:
                title = item.findtext("title") or ""
                desc = item.findtext("description") or ""
                link = item.findtext("link") or ""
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
        except Exception:
            continue

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {checked} | Найдено: {len(found)}")
    return found
