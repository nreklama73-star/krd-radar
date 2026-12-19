import urllib.request
import urllib.parse
import json
import re
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint

MAX_CHANNELS = [
    "stroyka_krd", "reklama_krd", "krasnodar_uslugi",
    "zakazy_reklama", "dizain_krd", "horeca_krd", "stroitelstvo_krd"
]

MAX_WEB_QUERIES = [
    'site:max.ru "фрезеровка" краснодар',
    'site:max.ru "раскрой" OR "композит" краснодар',
    'site:max.ru "вывеска" OR "фасад" краснодар',
    'site:listmax.ru краснодар строительство OR реклама'
]

def run_max_scout(seen: set) -> list:
    found = []
    checked = 0
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"}

    for ch in MAX_CHANNELS:
        url = f"https://max.ru/{ch}/__data.json"
        try:
            req = urllib.request.Request(url, headers=headers)
            raw = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            checked += 1
            data = json.loads(raw)
            blob = json.dumps(data, ensure_ascii=False)
            snippets = re.findall(r'"([А-ЯЁа-яёA-Za-z0-9\s.,!?\-:+()«»/]{35,600})"', blob)
            for s in snippets[:25]:
                cleaned = clean_text(s)
                fp = get_text_fingerprint(cleaned)
                if not fp or fp in seen:
                    continue
                if is_relevant(cleaned):
                    seen.add(fp)
                    cat = detect_category(cleaned)
                    found.append(f"{cat}\n🟦 Мессенджер MAX (канал: https://max.ru/{ch})\n\n{cleaned[:550]}")
        except Exception:
            continue

    for q in MAX_WEB_QUERIES:
        try:
            enc = urllib.parse.quote(q)
            url = f"https://html.duckduckgo.com/html/?q={enc}"
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            checked += 1
            blocks = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html, re.DOTALL)
            for b in blocks[:8]:
                cleaned = clean_text(b)
                fp = get_text_fingerprint(cleaned)
                if not fp or fp in seen:
                    continue
                if is_relevant(cleaned):
                    seen.add(fp)
                    cat = detect_category(cleaned)
                    found.append(f"{cat}\n🟦 Поиск по MAX ({q})\n\n{cleaned[:550]}")
        except Exception:
            continue

    print(f"[Разведчик 6 - MAX] Проверено источников: {checked} | Найдено: {len(found)}")
    return found
