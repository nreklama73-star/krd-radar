import re
import time
import urllib.request
import urllib.parse
import json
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
    "листовой"
]

SUPL_QUERIES = [
    "композит",
    "акп",
    "фасадные кассеты",
    "фрезеровка",
    "раскрой",
    "вывеска",
    "объемные буквы",
    "акрил",
    "пвх"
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
                    return text[start:i+1]
    return None

def run_web_scout(seen):
    found = []
    kwork_checked = 0
    supl_checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9"
    }

    for q in KWORK_QUERIES:
        try:
            url = f"https://kwork.ru/projects?keyword={urllib.parse.quote(q)}&view=0"
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
            raw_json = _extract_json_object(html, '"wantsListData":')
            if not raw_json:
                continue
            data = json.loads(raw_json)
            wants = data.get("wants", [])
        except Exception as e:
            print(f"[Разведчик 3 - Kwork] Ошибка по '{q}': {e}")
            continue

        for w in wants[:40]:
            w_id = w.get("id")
            if not w_id:
                continue
            link = f"https://kwork.ru/projects/{w_id}/view"
            if link in seen:
                continue

            kwork_checked += 1
            try:
                budget = float(w.get("priceLimit") or 0)
            except Exception:
                budget = 0

            if budget < MIN_KWORK_BUDGET:
                seen.add(link)
                continue

            title = clean_text(w.get("name", ""))
            desc = clean_text(w.get("description", ""))
            full_text = f"{title}. {desc} (Бюджет до {int(budget)} руб.)"

            if is_relevant(full_text):
                seen.add(link)
                cat = detect_category(full_text)
                found.append((f"{cat}\n📍 Источник: Kwork от {MIN_KWORK_BUDGET} ₽ ({q})", link, full_text[:500]))

        time.sleep(1.0)

    for sq in SUPL_QUERIES:
        try:
            url = f"https://supl.biz/orders/?q={urllib.parse.quote(sq)}"
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"[Разведчик 3 - Supl.biz] Ошибка по '{sq}': {e}")
            continue

        links_found = re.findall(r'href="(/orders/[^"]+)"', html)
        unique_paths = []
        for p in links_found:
            if p not in unique_paths and re.search(r'\d+', p):
                unique_paths.append(p)

        for path in unique_paths[:15]:
            link = f"https://supl.biz{path}"
            if link in seen:
                continue
            supl_checked += 1
            try:
                order_html = urllib.request.urlopen(urllib.request.Request(link, headers=headers), timeout=15).read().decode("utf-8", errors="ignore")
                h1_m = re.search(r'<h1[^>]*>(.*?)</h1>', order_html, re.S)
                desc_m = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]+)"', order_html, re.I)
                title = clean_text(h1_m.group(1)) if h1_m else ""
                desc = clean_text(desc_m.group(1)) if desc_m else ""
                full_text = f"{title}. {desc}".strip()
                if not full_text:
                    continue
                if is_relevant(full_text):
                    seen.add(link)
                    cat = detect_category(full_text)
                    found.append((f"{cat}\n📍 Источник: B2B-биржа Supl.biz ({sq})", link, full_text[:500]))
                time.sleep(0.6)
            except Exception:
                continue

        time.sleep(1.0)

    print(f"[Разведчик 3 - Биржи] Kwork проверено: {kwork_checked} (порог {MIN_KWORK_BUDGET} ₽) | Supl.biz B2B проверено: {supl_checked} | Найдено: {len(found)}")
    return found
