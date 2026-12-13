import re
import gzip
import time
import json
import urllib.request
import urllib.parse
import http.cookiejar
from analyzer import clean_text, is_relevant, detect_category

MIN_KWORK_BUDGET = 5000

KWORK_QUERIES = [
    "3D модель",
    "чертеж",
    "фасад",
    "вывеска",
    "ЧПУ",
    "раскрой",
    "макет",
    "развертка"
]

# Стоп-слова для Kwork (отсекаем программирование, игры и полиграфию до ИИ)
KWORK_NOISE = [
    "сайт", "лендинг", "логотип", "визитк", "буклет", "инфографик",
    "wildberries", "ozon", "маркетплейс", "игра", "персонаж", "анимац",
    "blender", "unreal", "unity", "банер", "баннер для соцсетей"
]

SUPL_QUERIES = [
    "композит",
    "акп",
    "фасадные кассеты",
    "3d фасад",
    "вентфасад",
    "фрезеровка",
    "раскрой",
    "вывеска",
    "объемные буквы",
    "акрил",
    "оргстекло",
    "пвх",
    "изделия из фанеры",
    "таблички"
]


def _make_opener():
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    opener.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
        ("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"),
        ("Accept-Language", "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"),
        ("Accept-Encoding", "gzip, deflate"),
        ("Connection", "keep-alive"),
        ("Upgrade-Insecure-Requests", "1")
    ]
    return opener


def _fetch_html(opener, url, timeout=20):
    resp = opener.open(url, timeout=timeout)
    raw = resp.read()
    if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", errors="ignore")


def _extract_json_object(text, marker):
    idx = text.find(marker)
    if idx == -1:
        return None
    start = text.find("{", idx)
    if start == -1:
        return None

    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except Exception:
                        return None
    return None


def _scan_kwork(opener, seen, found):
    checked = 0
    kwork_host = ".".join(["kwork", "ru"])

    for q in KWORK_QUERIES:
        url = f"https://{kwork_host}/projects?keyword={urllib.parse.quote(q)}"
        try:
            html = _fetch_html(opener, url, timeout=20)
        except Exception as e:
            print(f"[Разведчик 3 - Kwork] Ошибка по '{q}': {e}")
            continue

        data_obj = _extract_json_object(html, "wantsListData")
        if not data_obj:
            continue

        wants = []
        if isinstance(data_obj.get("wants"), list):
            wants = data_obj["wants"]
        elif isinstance(data_obj.get("pagination"), dict) and isinstance(data_obj["pagination"].get("data"), list):
            wants = data_obj["pagination"]["data"]

        for item in wants:
            want_id = item.get("id")
            if not want_id:
                continue

            link = f"https://{kwork_host}/projects/{want_id}/view"
            if link in seen:
                continue

            price_raw = item.get("priceLimit") or item.get("possiblePriceLimit") or 0
            try:
                price_val = int(float(str(price_raw).replace(" ", "")))
            except Exception:
                price_val = 0

            if price_val > 0 and price_val < MIN_KWORK_BUDGET:
                continue

            title = clean_text(item.get("name", ""))
            desc = clean_text(item.get("description", ""))
            raw_combined = f"{title}. {desc}"

            if any(noise in raw_combined.lower() for noise in KWORK_NOISE):
                continue

            checked += 1
            budget_str = f"Бюджет: {price_val} ₽" if price_val > 0 else "Бюджет не указан"
            # Добавляем маркер заказа биржи, чтобы analyzer.py не требовал слово "ищу"
            check_text = f"[Заказ с биржи Kwork: нужно сделать] {raw_combined} ({budget_str})"
            display_text = f"{raw_combined} ({budget_str})"

            if is_relevant(check_text):
                seen.add(link)
                cat = detect_category(check_text)
                found.append((f"{cat}\n📍 Источник: Kwork ({budget_str})", link, display_text[:500]))

        time.sleep(1.2)

    return checked


def _scan_supl(opener, seen, found):
    checked = 0
    supl_host = ".".join(["supl", "biz"])

    try:
        _fetch_html(opener, f"https://{supl_host}/orders/", timeout=15)
        time.sleep(0.8)
    except Exception:
        pass

    for q in SUPL_QUERIES:
        url = f"https://{supl_host}/orders/?q={urllib.parse.quote(q)}"
        try:
            html = _fetch_html(opener, url, timeout=20)
        except Exception as e:
            print(f"[Разведчик 3 - Supl.biz] Ошибка по '{q}': {e}")
            continue

        matches = re.findall(r'href="(/orders/[^"#?]+/)"[^>]*>(.*?)</a>', html, re.S)
        local_links = set()

        for rel_url, raw_title in matches:
            if rel_url in ("/orders/", "/orders/create/"):
                continue
            full_link = f"https://{supl_host}{rel_url}"
            if full_link in seen or full_link in local_links:
                continue
            local_links.add(full_link)

            title = clean_text(raw_title)
            if len(title) < 8:
                continue

            checked += 1
            pos = html.find(rel_url)
            snippet_raw = html[pos:pos + 1200] if pos != -1 else ""
            snippet = clean_text(snippet_raw)
            display_text = f"{title}. {snippet[:400]}"
            # Добавляем маркер B2B-заказа, чтобы analyzer.py проверял только тематику и стоп-слова
            check_text = f"[B2B заказ с биржи Supl.biz: нужно изготовить] {display_text}"

            if is_relevant(check_text):
                seen.add(full_link)
                cat = detect_category(check_text)
                found.append((f"{cat}\n📍 Источник: Supl.biz B2B ({q})", full_link, display_text[:500]))

        time.sleep(1.2)

    return checked


def run_web_scout(seen):
    found = []
    opener = _make_opener()

    kwork_checked = _scan_kwork(opener, seen, found)
    supl_checked = _scan_supl(opener, seen, found)

    print(
        f"[Разведчик 3 - Биржи] Kwork проверено: {kwork_checked} (порог {MIN_KWORK_BUDGET} ₽) | "
        f"Supl.biz B2B проверено: {supl_checked} | Найдено: {len(found)}"
    )
    return found

