import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from analyzer import is_relevant_lead, detect_category, clean_text, get_text_fingerprint
from proxy_helper import fetch_with_fallback

RSS_FEEDS = [
    ("Форум CNC-Club (Все новые темы)", "https://cnc-club.ru/forum/feed.php?mode=topics", True),
    ("Форум CNC-Club (Новые сообщения)", "https://cnc-club.ru/forum/feed.php", True),
    ("FL.ru (Заказы: Архитектура и инжиниринг)", "https://www.fl.ru/rss/all.xml?category=14", True),
    ("Форум Мастерград (Строительство и ремонт)", "https://mastergrad.com/forums/rss/", True),
]

WEB_QUERIES = [
    '"ищу" "фрезеровка" краснодар',
    '"нужен раскрой" фанеры OR пвх OR композита краснодар',
    '"кто режет" OR "где вырезать" фанеру OR акрил краснодар',
    '"фрезеровка композита" OR "фасадные кассеты" подрядчик краснодар',
    '"посуда из дерева" "для ресторана" OR "оптом" заказать',
    '"доски для подачи" OR "доски для стейков" с логотипом заказать',
    'site:youdo.com/krasnodar фрезеровка OR раскрой OR лазерная резка',
    'site:mastergrad.com краснодар чпу OR фрезеровка OR фасад',
]

PUBLIC_TG_WEB_CHANNELS = [
    "krd_reklama", "reklama_krasnodar", "stroika_krd",
    "remont_krd", "mebel_krasnodar", "horeca_krd", "fasady_krd"
]


def _parse_rss(feed_name, feed_url, seen, use_proxy_first=True):
    results = []
    checked = 0
    try:
        xml_data = fetch_with_fallback(feed_url, timeout=8, use_proxy_first=use_proxy_first)
    except Exception as e:
        print(f"[Разведчик 3 - RSS] {feed_name}: недоступен ({e})")
        return results, checked

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return results, checked

    items = root.findall(".//item")
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        items = root.findall(".//atom:entry", ns)

    for item in items[:25]:
        title_el = item.find("title")
        link_el = item.find("link")
        desc_el = item.find("description")

        if title_el is None:
            title_el = item.find("{http://www.w3.org/2005/Atom}title")
        if link_el is None:
            link_el = item.find("{http://www.w3.org/2005/Atom}link")
        if desc_el is None:
            desc_el = item.find("{http://www.w3.org/2005/Atom}content")

        title = clean_text(title_el.text) if (title_el is not None and title_el.text) else ""
        desc = clean_text(desc_el.text) if (desc_el is not None and desc_el.text) else ""
        link = ""
        if link_el is not None:
            link = (link_el.text or link_el.attrib.get("href", "")).strip()

        if not link or link in seen:
            continue

        full_text = f"{title}. {desc}".strip()
        txt_hash = get_text_fingerprint(full_text)
        if txt_hash and txt_hash in seen:
            seen.add(link)
            continue

        checked += 1
        seen.add(link)
        if txt_hash:
            seen.add(txt_hash)

        if is_relevant_lead(full_text, source_name=feed_name):
            cat = detect_category(full_text)
            results.append((f"{cat}\n📍 Источник: {feed_name}", link, full_text[:500]))

    return results, checked


def _search_duckduckgo_html(query, seen):
    results = []
    checked = 0
    encoded_q = urllib.parse.quote(query)
    url = f"https://html.duckduckgo.com/html/?q={encoded_q}&kl=ru-ru"

    try:
        html_text = fetch_with_fallback(url, timeout=8, use_proxy_first=False)
    except Exception as e:
        print(f"[Разведчик 3 - Web] Поиск '{query}': недоступен ({e})")
        return results, checked

    blocks = re.findall(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
        html_text,
        re.S
    )

    for raw_link, raw_title, raw_snippet in blocks[:10]:
        link = raw_link
        if "uddg=" in link:
            m = re.search(r"uddg=([^&]+)", link)
            if m:
                link = urllib.parse.unquote(m.group(1))

        if not link.startswith("http") or link in seen:
            continue

        title = clean_text(raw_title)
        snippet = clean_text(raw_snippet)
        full_text = f"{title}. {snippet}".strip()
        txt_hash = get_text_fingerprint(full_text)
        if txt_hash and txt_hash in seen:
            seen.add(link)
            continue

        checked += 1
        seen.add(link)
        if txt_hash:
            seen.add(txt_hash)

        if is_relevant_lead(full_text, source_name="Веб-поиск РФ"):
            cat = detect_category(full_text)
            results.append((f"{cat}\n📍 Источник: Веб-поиск", link, full_text[:500]))

    return results, checked


def _scan_public_tg_web(seen):
    results = []
    checked = 0
    for ch in PUBLIC_TG_WEB_CHANNELS:
        url = f"https://t.me/s/{ch}"
        try:
            html_text = fetch_with_fallback(url, timeout=7, use_proxy_first=False)
        except Exception:
            continue

        posts = re.findall(
            r'data-post="([^"]+)"[^>]*>.*?<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            html_text,
            re.S
        )
        for post_ref, raw_msg in posts[-15:]:
            link = f"https://t.me/{post_ref}"
            msg_key = f"tg_web_{post_ref}"
            if msg_key in seen or link in seen:
                continue

            text = clean_text(raw_msg)
            txt_hash = get_text_fingerprint(text)
            if txt_hash and txt_hash in seen:
                seen.add(msg_key)
                continue

            checked += 1
            seen.add(msg_key)
            if txt_hash:
                seen.add(txt_hash)

            if is_relevant_lead(text, source_name=f"TG Web @{ch}"):
                cat = detect_category(text)
                results.append((f"{cat}\n📍 Источник: Telegram (веб) @{ch}", link, text[:500]))
        time.sleep(0.4)
    return results, checked


def run_web_scout(seen):
    all_found = []
    total_checked = 0

    for feed_name, feed_url, use_proxy in RSS_FEEDS:
        items, cnt = _parse_rss(feed_name, feed_url, seen, use_proxy_first=use_proxy)
        all_found.extend(items)
        total_checked += cnt
        time.sleep(0.5)

    for q in WEB_QUERIES:
        items, cnt = _search_duckduckgo_html(q, seen)
        all_found.extend(items)
        total_checked += cnt
        time.sleep(0.8)

    tg_web_items, tg_web_cnt = _scan_public_tg_web(seen)
    all_found.extend(tg_web_items)
    total_checked += tg_web_cnt

    print(f"[Разведчик 3 - Web/RSS] Проверено записей: {total_checked} | Найдено: {len(all_found)}")
    return all_found
