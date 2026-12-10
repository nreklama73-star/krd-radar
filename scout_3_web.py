import re
import time
import urllib.request
from analyzer import clean_text, is_relevant, detect_category

WEB_SOURCES = [
    ("Вся металлообработка (Краснодар)", "https://vsyametalloobrabotka.ru", "https://vsyametalloobrabotka.ru"),
    ("Вся металлообработка (Резка металла)", "https://vsyametalloobrabotka.ru", "https://vsyametalloobrabotka.ru"),
    ("Металлообработчики (Краснодар)", "https://metalloobrabotchiki.ru", "https://metalloobrabotchiki.ru"),
    ("Metallportal (Открытые заказы)", "https://metallportal.com", "https://metallportal.com"),
    ("Всем Подряд (Фасады Краснодар)", "https://vsem-podryad.ru", "https://vsem-podryad.ru"),
    ("РосТендер (Композитные панели)", "https://rostender.info", "https://rostender.info"),
    ("РосТендер (Фасады Краснодар)", "https://rostender.info", "https://rostender.info")
]

def run_web_scout(seen):
    found = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9"
    }

    for source_name, page_url, base_domain in WEB_SOURCES:
        try:
            req = urllib.request.Request(page_url, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"[Разведчик 3 - WEB] Площадка недоступна ({source_name}): {e}")
            continue

        links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I)
        for href, raw_title in links:
            href = href.strip()
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue

            if href.startswith("/"):
                full_link = base_domain + href
            elif href.startswith("http"):
                full_link = href
            else:
                continue

            # Отсекаем общие навигационные ссылки разделов
            if full_link.rstrip("/") == base_domain.rstrip("/") or full_link.rstrip("/") == page_url.rstrip("/"):
                continue

            if full_link in seen:
                continue

            title = clean_text(raw_title)
            if len(title) < 25:
                continue

            if is_relevant(title):
                seen.add(full_link)
                cat = detect_category(title)
                found.append((f"{cat}\n📍 Источник: {source_name}", full_link, title[:500]))

        time.sleep(0.5)

    print(f"[Разведчик 3 - WEB] Проверено бирж: {len(WEB_SOURCES)}, найдено: {len(found)}")
    return found
