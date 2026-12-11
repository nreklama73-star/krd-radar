import re
import time
import urllib.request
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category

WEB_QUERIES = [
    "раскрой композита Краснодар",
    "фрезеровка ЧПУ заказать Краснодар",
    "раскрой ПВХ акрила Краснодар",
    "изготовление вывески объемные буквы Краснодар тендер",
    "фрезеровка композита Сочи Адлер",
    "раскрой ЧПУ Новороссийск Анапа",
    "акриловый камень столешница заказать Краснодар",
    "развертка фасадных кассет заказать",
    "макет резка фанеры фрезеровка заказать"
]

BAD_DOMAINS = [
    "avito.ru", "2gis.ru", "yandex.ru/maps", "uslugi.yandex.ru",
    "zoon.ru", "yell.ru", "profi.ru", "pulscen.ru", "tiu.ru"
]

def run_web_scout(seen):
    found = []
    total_links_checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }
    search_url = "https://" + ".".join(["html", "duckduckgo", "com"]) + "/html/"

    for query in WEB_QUERIES:
        try:
            data = urllib.parse.urlencode({"q": query}).encode("utf-8")
            req = urllib.request.Request(search_url, data=data, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"[Разведчик 3 - WEB] Ошибка поиска '{query}': {e}")
            continue

        blocks = html.split('class="result__body"')
        for block in blocks[1:12]:
            link_m = re.search(r'class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
            snip_m = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', block, re.S)
            if not link_m:
                continue

            raw_url = link_m.group(1)
            if "uddg=" in raw_url:
                parsed = urllib.parse.parse_qs(urllib.parse.urlparse(raw_url).query)
                link = parsed.get("uddg", [raw_url])[0]
            else:
                link = raw_url

            if not link or link in seen:
                continue

            if any(bad in link.lower() for bad in BAD_DOMAINS):
                continue

            total_links_checked += 1
            title = clean_text(link_m.group(2))
            snippet = clean_text(snip_m.group(1)) if snip_m else ""
            full_text = f"{title}. {snippet}"

            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: Интернет / Биржи ({query})", link, full_text[:500]))

        time.sleep(1.5)

    print(f"[Разведчик 3 - WEB] Запросов: {len(WEB_QUERIES)} | Проверено новых ссылок: {total_links_checked} | Найдено: {len(found)}")
    return found
