import re
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import is_relevant, detect_category, clean_text, get_text_fingerprint
from proxy_helper import fetch_url_smart

RSS_FEEDS = [
    ("Форум CNC-Club (Все новые темы)", "https://cnc-club.ru/forum/feed.php?mode=topics"),
    ("Форум CNC-Club (Новые сообщения)", "https://cnc-club.ru/forum/feed.php"),
]

WEB_QUERIES = [
    '"ищу" "фрезеровка" краснодар',
    '"нужен раскрой" фанеры OR пвх OR композита краснодар',
    '"кто режет" OR "где вырезать" фанеру OR акрил краснодар',
    '"фрезеровка композита" OR "фасадные кассеты" подрядчик краснодар',
    '"посуда из дерева" "для ресторана" OR "оптом" заказать',
    '"доски для подачи" OR "доски для стейков" с логотипом заказать',
]

PUBLIC_TG_WEB_CHANNELS = [
    "krasnodar_reklama", "reklama_krd", "stroika_krd", "horeca_krd", "uslugi_krasnodar"
]

def run_web_scout(seen: set) -> list:
    leads = []
    checked = 0

    for title, url in RSS_FEEDS:
        try:
            xml_data = fetch_url_smart(url, timeout=8.0, try_proxy=True)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//{http://www.w3.org/2005/Atom}entry")[:20]:
                checked += 1
                t_el = item.find("{http://www.w3.org/2005/Atom}title")
                c_el = item.find("{http://www.w3.org/2005/Atom}content")
                l_el = item.find("{http://www.w3.org/2005/Atom}link")
                link = l_el.attrib.get("href", url) if l_el is not None else url
                if link in seen:
                    continue
                seen.add(link)
                text = clean_text(f"{t_el.text if t_el is not None else ''} {c_el.text if c_el is not None else ''}")
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    continue
                if is_relevant(text):
                    if fp:
                        seen.add(fp)
                    leads.append(f"{detect_category(text)}\nИсточник: {link}\n\n{text[:700]}")
        except Exception as e:
            print(f"[Разведчик 3 - RSS] {title}: временно недоступен ({e})")

    for ch in PUBLIC_TG_WEB_CHANNELS:
        try:
            html = fetch_url_smart(f"https://t.me/s/{ch}", timeout=8.0, try_proxy=False)
            blocks = re.findall(r'data-post="([^"]+)"[^>]*>.*?class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', html, re.S)
            for post_id, raw_msg in blocks[-20:]:
                checked += 1
                uid = f"tgweb_{post_id}"
                if uid in seen:
                    continue
                seen.add(uid)
                text = clean_text(raw_msg)
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    continue
                if is_relevant(text):
                    if fp:
                        seen.add(fp)
                    leads.append(f"{detect_category(text)}\nИсточник: https://t.me/{post_id}\n\n{text[:700]}")
        except Exception:
            continue

    for q in WEB_QUERIES:
        try:
            encoded = urllib.parse.quote(q)
            html = fetch_url_smart(f"https://html.duckduckgo.com/html/?q={encoded}", timeout=8.0, try_proxy=True)
            snippets = re.findall(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', html, re.S)
            for href, title_raw, snip_raw in snippets[:8]:
                checked += 1
                if href in seen:
                    continue
                seen.add(href)
                text = clean_text(f"{title_raw} {snip_raw}")
                fp = get_text_fingerprint(text)
                if fp and fp in seen:
                    continue
                if is_relevant(text):
                    if fp:
                        seen.add(fp)
                    leads.append(f"{detect_category(text)}\nИсточник: {href}\n\n{text[:700]}")
        except Exception as e:
            print(f"[Разведчик 3 - Web] Поиск '{q}': {e}")

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {checked} | Найдено: {len(leads)}")
    return leads
