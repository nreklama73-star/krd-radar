import re
import time
import urllib.request
import urllib.parse
from analyzer import clean_text, get_text_fingerprint

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.5"
}

TENDER_QUERIES = [
    ("фасадные кассеты", "⚡ Тендер / Закупка: Фасадные кассеты и АКП"),
    ("облицовка композитными панелями", "⚡ Тендер / Закупка: Композит и вентфасад"),
    ("изготовление вывески", "⚡ Тендер / Закупка: Вывески и наружная реклама"),
    ("объемные световые буквы", "⚡ Тендер / Закупка: Вывески и объёмные буквы"),
    ("фрезеровка чпу", "⚡ Тендер / Закупка: ЧПУ-фрезеровка"),
    ("информационные стенды таблички", "⚡ Тендер / Закупка: Стенды и таблички"),
    ("доски разделочные деревянные", "🍽 Тендер / Закупка: Посуда и доски из дерева"),
    ("посуда деревянная", "🍽 Тендер / Закупка: Посуда из дерева"),
    ("подносы деревянные", "🍽 Тендер / Закупка: Подносы из дерева"),
]

# Регион 23 — Краснодарский край (ЮФО)
REGION_PARAMS = "regions=5277346"


def _fetch_html(url, timeout=22):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def run_tender_scout(seen):
    print("=== Запуск Разведчика 5 (Коммерческие и госзакупки ЮФО) ===")
    found = []
    checked = 0

    for keyword, category_label in TENDER_QUERIES:
        encoded_kw = urllib.parse.quote(keyword)
        url = (
            f"https://zakupki.gov.ru/epz/order/extendedsearch/results.html"
            f"?searchString={encoded_kw}&morphology=on&{REGION_PARAMS}&af=on&sortBy=UPDATE_DATE&recordsPerPage=_10"
        )
        try:
            html_text = _fetch_html(url)
        except Exception as e:
            print(f"[Разведчик 5 - Тендеры] Запрос '{keyword}' недоступен: {e}")
            time.sleep(1.0)
            continue

        blocks = re.findall(
            r'<div class="search-registry-entry-block[^"]*">(.*?)</div>\s*</div>\s*</div>',
            html_text,
            re.S
        )
        if not blocks:
            blocks = re.findall(
                r'href="(/epz/order/notice/[^"]+)"[^>]*>(.*?)</a>',
                html_text,
                re.S
            )
            for rel_link, raw_title in blocks[:6]:
                full_link = "https://zakupki.gov.ru" + rel_link.split("&")[0]
                if full_link in seen:
                    continue
                title = clean_text(raw_title)
                if len(title) < 12:
                    continue
                txt_hash = get_text_fingerprint(title)
                if txt_hash and txt_hash in seen:
                    seen.add(full_link)
                    continue
                checked += 1
                seen.add(full_link)
                if txt_hash:
                    seen.add(txt_hash)
                found.append((
                    f"{category_label}\n📍 Источник: Закупки ЮФО (Краснодарский край)",
                    full_link,
                    f"Закупка: {title}"[:500]
                ))
        else:
            for block in blocks[:6]:
                link_m = re.search(r'href="(/epz/order/notice/[^"]+)"', block)
                obj_m = re.search(r'registry-entry__body-value[^>]*>(.*?)</div>', block, re.S)
                price_m = re.search(r'price-block__value[^>]*>(.*?)</div>', block, re.S)
                cust_m = re.search(r'registry-entry__body-href[^>]*>(.*?)</div>', block, re.S)

                if not link_m or not obj_m:
                    continue

                full_link = "https://zakupki.gov.ru" + link_m.group(1).split("&")[0]
                if full_link in seen:
                    continue

                obj_text = clean_text(obj_m.group(1))
                price_text = clean_text(price_m.group(1)) if price_m else "Цена по запросу"
                cust_text = clean_text(cust_m.group(1)) if cust_m else "Заказчик ЮФО"

                txt_hash = get_text_fingerprint(obj_text)
                if txt_hash and txt_hash in seen:
                    seen.add(full_link)
                    continue

                checked += 1
                seen.add(full_link)
                if txt_hash:
                    seen.add(txt_hash)

                snippet = f"{obj_text}\n💰 Бюджет: {price_text}\n🏢 Заказчик: {cust_text}"
                found.append((
                    f"{category_label}\n📍 Источник: Официальные закупки (Краснодарский край)",
                    full_link,
                    snippet[:500]
                ))

        time.sleep(1.2)

    print(f"[Разведчик 5 - Тендеры] Проверено лотов: {checked} | Найдено: {len(found)}")
    return found
