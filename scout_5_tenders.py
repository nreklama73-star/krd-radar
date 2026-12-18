import re
import time
import urllib.parse
from analyzer import is_relevant_lead, detect_category, clean_text, get_text_fingerprint
from proxy_helper import fetch_with_fallback

TENDER_QUERIES = [
    "фасадные кассеты",
    "облицовка композитными панелями",
    "изготовление вывески",
    "объемные световые буквы",
    "фрезеровка чпу",
    "информационные стенды таблички",
    "доски разделочные деревянные",
    "посуда деревянная",
    "подносы деревянные",
]

STOP_GOV_WORDS = ["44-фз", "223-фз", "госзакупки", "еис", "zakupki.gov.ru", "обеспечение заявки"]


def run_tender_scout(seen):
    print("=== Запуск Разведчика 5 (Коммерческие закупки ЮФО через прокси-ротатор) ===")
    found = []
    checked = 0

    for query in TENDER_QUERIES:
        q_full = f'"{query}" краснодар коммерческий тендер OR закупка'
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(q_full)}&kl=ru-ru"
        try:
            html_text = fetch_with_fallback(url, timeout=8, use_proxy_first=True)
        except Exception as e:
            print(f"[Разведчик 5 - Тендеры] Запрос '{query}' недоступен: {e}")
            continue

        blocks = re.findall(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
            r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
            html_text,
            re.S
        )

        for raw_link, raw_title, raw_snippet in blocks[:6]:
            link = raw_link
            if "uddg=" in link:
                m = re.search(r"uddg=([^&]+)", link)
                if m:
                    link = urllib.parse.unquote(m.group(1))

            if not link.startswith("http") or link in seen:
                continue

            full_text = f"{clean_text(raw_title)}. {clean_text(raw_snippet)}".strip()
            low = full_text.lower()
            if any(w in low for w in STOP_GOV_WORDS):
                seen.add(link)
                continue

            fp = get_text_fingerprint(full_text)
            if fp and fp in seen:
                seen.add(link)
                continue

            checked += 1
            seen.add(link)
            if fp:
                seen.add(fp)

            if is_relevant_lead(full_text, source_name="Коммерческие закупки"):
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: Коммерческая закупка", link, full_text[:500]))

        time.sleep(0.8)

    print(f"[Разведчик 5 - Тендеры] Проверено лотов: {checked} | Найдено: {len(found)}")
    return found
