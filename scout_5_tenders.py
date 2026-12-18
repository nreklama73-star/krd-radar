import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint
from proxy_helper import fetch_url_with_proxy

TENDER_QUERIES = [
    "фасадные кассеты",
    "облицовка композитными панелями",
    "изготовление вывески",
    "объемные световые буквы",
    "фрезеровка чпу",
    "доски разделочные деревянные",
    "посуда деревянная",
]


def run_tenders_scout(seen: set) -> list:
    print("=== Запуск Разведчика 5 (Коммерческие закупки ЮФО) ===")
    leads = []
    checked = 0

    for q in TENDER_QUERIES:
        encoded = urllib.parse.quote(q)
        url = f"https://zakupki.gov.ru/epz/order/extendedsearch/rss.html?searchString={encoded}&morphology=on&fz223=on&regions=5277327"
        raw = fetch_url_with_proxy(url, timeout=8)
        if not raw:
            continue
        text_body = raw.lstrip()
        if not text_body.startswith("<?xml") and "<rss" not in text_body[:200]:
            continue
        try:
            root = ET.fromstring(text_body)
            for item in root.findall(".//item")[:10]:
                checked += 1
                title = clean_text(item.findtext("title") or "")
                desc = clean_text(item.findtext("description") or "")
                link = (item.findtext("link") or "").strip()
                full = f"{title}. {desc}"
                fp = get_text_fingerprint(full)
                if not fp or fp in seen:
                    continue
                seen.add(fp)
                if is_relevant(full):
                    cat = detect_category(full)
                    leads.append(f"{cat} [Закупки]\n{full[:400]}\n🔗 {link}")
        except Exception:
            continue

    print(f"[Разведчик 5 - Тендеры] Проверено лотов: {checked} | Найдено: {len(leads)}")
    return leads
