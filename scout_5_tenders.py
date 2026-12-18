import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint
from proxy_helper import fetch_url_smart

TENDER_QUERIES = [
    "фасадные кассеты",
    "облицовка композитными панелями",
    "изготовление вывески",
    "объемные световые буквы",
    "фрезеровка чпу",
    "доски разделочные деревянные",
    "посуда деревянная",
]

def run_tender_scout(seen: set) -> list:
    print("=== Запуск Разведчика 5 (Коммерческие и госзакупки ЮФО) ===")
    leads = []
    checked = 0

    for q in TENDER_QUERIES:
        try:
            encoded = urllib.parse.quote(q)
            url = f"https://zakupki.gov.ru/epz/order/extendedsearch/rss.html?searchString={encoded}&morphology=on&fz44=on&fz223=on&regions=5277328"
            xml_data = fetch_url_smart(url, timeout=8.0, try_proxy=True)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:10]:
                checked += 1
                title = item.findtext("title") or ""
                link = item.findtext("link") or ""
                desc = item.findtext("description") or ""
                uid = link or title
                if not uid or uid in seen:
                    continue
                seen.add(uid)
                text = clean_text(f"{title} {desc}")
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    continue
                if is_relevant(text):
                    if fp:
                        seen.add(fp)
                    leads.append(f"{detect_category(text)}\nИсточник: {link}\n\n{text[:700]}")
        except Exception as e:
            print(f"[Разведчик 5 - Тендеры] Запрос '{q}' недоступен: {e}")

    print(f"[Разведчик 5 - Тендеры] Проверено лотов: {checked} | Найдено: {len(leads)}")
    return leads
