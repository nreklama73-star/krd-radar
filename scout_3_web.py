import re
import time
import urllib.request
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category

SEARCH_QUERIES = [
    'site:avito.ru/krasnodar "ищу" фрезеровка OR раскрой OR чпу',
    'site:avito.ru/krasnodar "требуется" фрезеровка OR раскрой OR вывеска',
    'site:avito.ru/krasnodar "нужен" раскрой OR композит OR вывеска',
    'site:avito.ru/krasnodar "на заказ" вывеска OR буквы OR фасадные кассеты',
    'site:avito.ru/krasnodar "подарок на заказ" OR "гравировка на заказ"',
    'site:youdo.com "краснодар" вывеска OR фрезеровка OR раскрой OR фанера',
    'site:youdo.com "краснодар" подарок OR гравировка OR шкатулка OR столяр',
    'site:profi.ru/krasnodar вывеска OR фрезеровка OR раскрой OR столярные'
]

def _search_ddg_lite(query):
    url = "https://duckduckgo.com"
    data = urllib.parse.urlencode({"q": query, "kl": "ru-ru"}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept-Language": "ru-RU,ru;q=0.9"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"[Разведчик 3 - Web] Ошибка поиска '{query[:40]}': {e}")
        return []

    results = []
    links = re.findall(r'<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.DOTALL | re.IGNORECASE)
    snippets = re.findall(r'<td[^>]+class="result-snippet"[^>]*>(.*?)</td>', html, re.DOTALL | re.IGNORECASE)

    for idx, (href, raw_title) in enumerate(links):
        if "uddg=" in href:
            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            href = parsed.get("uddg", [href])[0]
        title = clean_text(raw_title)
        snippet = clean_text(snippets[idx]) if idx < len(snippets) else ""
        results.append((href, title, snippet))

    return results

def run_web_scout(seen):
    found = []
    total_checked = 0

    for q in SEARCH_QUERIES:
        items = _search_ddg_lite(q)
        for link, title, snippet in items:
            if not link or not link.startswith("http"):
                continue
            clean_link = link.split("?")[0]
            if clean_link in seen:
                continue

            total_checked += 1
            source_name = "Авито (Краснодар)" if "avito.ru" in clean_link else ("YouDo (Краснодар)" if "youdo.com" in clean_link else "Профи.ру (Краснодар)")
            full_text = f"[{source_name}] {title}. {snippet}"

            if is_relevant(full_text):
                seen.add(clean_link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: {source_name}", clean_link, f"{title}\n{snippet}"[:500]))

        time.sleep(2.5)

    print(f"[Разведчик 3 - Web/Авито] Проверено объявлений: {total_checked} | Найдено: {len(found)}")
    return found
