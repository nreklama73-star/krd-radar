import time
import urllib.request
import urllib.parse
import json
from analyzer import clean_text, is_relevant, detect_category

KWORK_QUERIES = [
    "3D модель",
    "чертеж",
    "фасад",
    "вывеска",
    "ЧПУ",
    "раскрой",
    "макет",
    "листовой"
]

def _extract_json_object(text, marker):
    idx = text.find(marker)
    if idx == -1:
        return None
    start = text.find("{", idx + len(marker))
    if start == -1:
        return None
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
    return None

def run_web_scout(seen):
    found = []
    total_items_checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"
    }

    for q in KWORK_QUERIES:
        try:
            url = f"https://kwork.ru/projects?keyword={urllib.parse.quote(q)}&view=0"
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")

            raw_json = _extract_json_object(html, '"wantsListData":')
            if not raw_json:
                print(f"[Разведчик 3 - Биржи] Не найден блок данных Kwork по '{q}'")
                continue

            data = json.loads(raw_json)
            wants = data.get("wants", [])
        except Exception as e:
            print(f"[Разведчик 3 - Биржи] Ошибка Kwork по '{q}': {e}")
            continue

        for w in wants[:40]:
            w_id = w.get("id")
            if not w_id:
                continue
            link = f"https://kwork.ru/projects/{w_id}/view"
            if link in seen:
                continue

            total_items_checked += 1
            title = clean_text(w.get("name", ""))
            desc = clean_text(w.get("description", ""))
            price = w.get("priceLimit", "")
            full_text = f"{title}. {desc} (Бюджет до {price} руб.)"

            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: Kwork ({q})", link, full_text[:500]))

        time.sleep(1.2)

    print(f"[Разведчик 3 - Биржи] Проверено заказов на Kwork: {total_items_checked} | Найдено: {len(found)}")
    return found
