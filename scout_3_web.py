import re
import time
import urllib.request
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint

WEB_QUERIES = [
    "ищу фрезеровку краснодар",
    "раскрой композита краснодар",
    "фрезеровка акп краснодар",
    "изготовление вывески краснодар",
    "фасадные кассеты краснодар",
    "доски для стейков заказать оптом",
    "посуда из дерева для ресторана заказать"
]


def run_web_scout(seen):
    found = []
    checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9"
    }

    for q in WEB_QUERIES:
        full_q = f'{q} (site:youdo.com OR site:avito.ru OR site:profi.ru OR site:mastergrad.com OR site:vk.com)'
        encoded_q = urllib.parse.quote(full_q)
        url = f"https://html.duckduckgo.com/html/?q={encoded_q}"
        try:
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", errors="ignore")

            results = re.findall(
                r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
                html,
                re.DOTALL
            )
            for raw_link, raw_title, raw_desc in results[:8]:
                title = clean_text(re.sub(r'<[^>]+>', ' ', raw_title))
                desc = clean_text(re.sub(r'<[^>]+>', ' ', raw_desc))

                link = raw_link
                if "uddg=" in raw_link:
                    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(raw_link).query)
                    link = parsed.get("uddg", [raw_link])[0]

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
            time.sleep(1.2)
        except Exception as e:
            print(f"[Разведчик 3 - Web] Ошибка поиска '{q}': {e}")
            continue

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {checked} | Найдено: {len(found)}")
    return found
