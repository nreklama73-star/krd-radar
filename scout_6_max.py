import re
import json
import urllib.request
import urllib.parse
from analyzer import clean_text, is_relevant, detect_category, get_text_fingerprint, get_clean_pitch

MAX_PUBLIC_CHANNELS = [
    "stroyka_krd", "reklama_krd", "krasnodar_uslugi", "zakazy_reklama",
    "dizain_krd", "horeca_krd", "stroitelstvo_krasnodar", "krd_obyavleniya"
]

MAX_SEARCH_QUERIES = [
    'site:max.ru "фрезеровка" краснодар',
    'site:max.ru "раскрой" OR "композит" краснодар',
    'site:max.ru "вывеска" OR "фасад" краснодар',
    'site:max.ru "посуда" OR "доски" ресторан',
    'site:listmax.ru краснодар стройка OR реклама'
]

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')

def _wa_url(phone_raw: str, pitch: str) -> str:
    digits = re.sub(r'\D', '', phone_raw)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    if len(digits) != 11:
        return ""
    return f"https://wa.me/{digits}?text={urllib.parse.quote(pitch)}"

def _fetch_url(url: str, timeout: int = 8) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def run_max_scout(seen: set) -> list:
    leads = []
    checked = 0

    for ch in MAX_PUBLIC_CHANNELS:
        url = f"https://max.ru/{ch}"
        try:
            html = _fetch_url(url, timeout=8)
            blocks = re.findall(r'<p[^>]*>(.*?)</p>', html, re.DOTALL)
            for raw_b in blocks[:25]:
                text = clean_text(raw_b)
                if len(text) < 25:
                    continue
                checked += 1
                fp = get_text_fingerprint(text)
                uid = fp or f"max_{ch}_{hash(text[:80])}"
                if uid in seen:
                    continue
                seen.add(uid)
                if is_relevant(text):
                    cat = detect_category(text)
                    pitch = get_clean_pitch(text)
                    phones = PHONE_RE.findall(text)
                    wa_str = f"\n💬 Отправить КП в WhatsApp: {_wa_url(phones[0], pitch)}" if phones else ""
                    leads.append(f"{cat}\n🟦 Мессенджер MAX: {url}\n\n{text[:600]}{wa_str}")
        except Exception:
            continue

    for q in MAX_SEARCH_QUERIES:
        try:
            search_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(q)}"
            html = _fetch_url(search_url, timeout=8)
            snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html, re.DOTALL)
            links = re.findall(r'class="result__url"[^>]*>(.*?)</a>', html, re.DOTALL)
            for idx, raw_s in enumerate(snippets[:10]):
                text = clean_text(raw_s)
                checked += 1
                fp = get_text_fingerprint(text)
                if not fp or fp in seen:
                    continue
                seen.add(fp)
                if is_relevant(text):
                    cat = detect_category(text)
                    pitch = get_clean_pitch(text)
                    src = clean_text(links[idx]) if idx < len(links) else "max.ru"
                    phones = PHONE_RE.findall(text)
                    wa_str = f"\n💬 Отправить КП в WhatsApp: {_wa_url(phones[0], pitch)}" if phones else ""
                    leads.append(f"{cat}\n🟦 Мессенджер MAX (поиск): https://{src.lstrip('/')}\n\n{text[:600]}{wa_str}")
        except Exception:
            continue

    print(f"[Разведчик 6 - MAX] Проверено записей: {checked} | Найдено: {len(leads)}")
    return leads
