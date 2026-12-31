import ssl
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint

try:
    from proxy_helper import fetch_url_smart as _fetch
except ImportError:
    try:
        from proxy_helper import fetch_with_proxy as _fetch
    except ImportError:
        try:
            from proxy_helper import get_url as _fetch
        except ImportError:
            _fetch = None

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

TENDER_QUERIES = [
    "фасадные кассеты",
    "облицовка композитными панелями",
    "изготовление вывески",
    "объемные световые буквы",
    "фрезеровка чпу",
    "доски разделочные деревянные",
    "посуда деревянная",
]

UFO_REGIONS = "5277327,5277335,5277317,5277318,5277319,5277321,8408974,8408975"


def _safe_fetch(url: str, timeout: float = 10.0) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
        "Referer": "https://zakupki.gov.ru/",
    }
    if _fetch is not None:
        try:
            res = _fetch(url, timeout=timeout, headers=headers)
            if isinstance(res, bytes):
                return res.decode("utf-8", errors="ignore")
            return str(res or "")
        except TypeError:
            try:
                res = _fetch(url)
                if isinstance(res, bytes):
                    return res.decode("utf-8", errors="ignore")
                return str(res or "")
            except Exception:
                pass
        except Exception:
            pass
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _parse_rss_items(xml_text: str):
    items = []
    if not xml_text:
        return items
    cleaned = xml_text.lstrip()
    if "<item>" not in cleaned and "<rss" not in cleaned[:300]:
        return items
    try:
        root = ET.fromstring(cleaned)
        for item in root.findall(".//item")[:10]:
            title = clean_text(item.findtext("title") or "")
            desc = clean_text(item.findtext("description") or "")
            link = (item.findtext("link") or "").strip()
            if title or desc:
                items.append((title, desc, link))
    except Exception:
        pass
    return items


def _fetch_tenders_for_query(q: str):
    encoded = urllib.parse.quote(q)
    eis_url = (
        f"https://zakupki.gov.ru/epz/order/extendedsearch/rss.html"
        f"?searchString={encoded}&morphology=on&fz44=on&fz223=on&af=on&regions={UFO_REGIONS}"
    )
    raw_eis = _safe_fetch(eis_url, timeout=10.0)
    items = _parse_rss_items(raw_eis)
    if items:
        return items

    fallback_q = urllib.parse.quote_plus(
        f'{q} (Краснодар OR Ростов OR ЮФО) (site:zakupki.gov.ru OR site:rostender.info OR site:b2b-center.ru)'
    )
    bing_url = f"https://www.bing.com/search?q={fallback_q}&format=rss"
    raw_bing = _safe_fetch(bing_url, timeout=10.0)
    return _parse_rss_items(raw_bing)


def run_tenders_scout(seen: set) -> list:
    print("=== Запуск Разведчика 5 (Коммерческие закупки ЮФО) ===")
    leads = []
    checked = 0

    for q in TENDER_QUERIES:
        items = _fetch_tenders_for_query(q)
        for title, desc, link in items:
            checked += 1
            full = clean_text(f"{title}. {desc}")
            fp = get_text_fingerprint(full)
            if not fp or fp in seen:
                continue
            seen.add(fp)
            if link:
                seen.add(link)
            if is_relevant(full):
                cat = detect_category(full)
                leads.append(f"{cat} [Закупки]\n{full[:400]}\n🔗 {link}")
        time.sleep(1.5)

    print(f"[Разведчик 5 - Тендеры] Проверено лотов: {checked} | Найдено: {len(leads)}")
    return leads
