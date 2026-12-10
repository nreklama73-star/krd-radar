import os
import re
import time
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TG_BOT_TOKEN") or ""
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID") or os.environ.get("TG_CHAT_ID") or ""
VK_TOKEN = os.environ.get("VK_TOKEN") or ""

CHANNELS = [
    "vsem_podryad",
    "metallportal",
    "zakaz_chpu",
    "chpu_zakazy",
    "zakazy_reklama",
    "reklama_zakaz_rf",
    "stroika_zakaz_krd",
    "subpodryad_krd",
    "dizain_otdelka_krd",
    "stroitelstvo_krasnodar",
    "reklama_krasnodar",
    "sochi_stroika_remont",
    "gelendzhik_stroika",
    "anapa_stroika_remont"
]

VK_QUERIES = [
    "фрезеровка Краснодар",
    "раскрой композита Краснодар",
    "раскрой фанеры Краснодар",
    "резка ПВХ акрила Краснодар",
    "кассеты АКП Краснодар",
    "искусственный камень подоконник Краснодар",
    "ЧПУ раскрой Краснодар"
]

RSS_FEEDS = [
    "https://" + ".".join(["profi", "ru"]) + "/rss/krasnodar/remont/",
    "https://" + ".".join(["www", "remontnik", "ru"]) + "/krasnodar/orders/rss/"
]

ACTION_ROOTS = [
    "ищу", "нужен", "нужна", "нужно", "нужны", "требует", "подскаж",
    "кто делает", "кто может", "сделат", "изготов", "заказат",
    "раскро", "распил", "резк", "выреза", "пореза", "фрезер",
    "согнут", "погнут", "гибк"
]

MATERIAL_ROOTS = [
    "композит", "акп", "алюкобонд", "акрил", "оргстекл", "пвх",
    "пластик", "полистирол", "фанер", "массив", "искусственн",
    "кассет", "входн", "вывеск", "букв", "перегородк",
    "подоконник", "столешниц", "стенд", "чпу", "3d"
]

STOP_WORDS = [
    "продам", "продаю", "продажа", "остатк", "купить лист",
    "ваканси", "резюме", "ищу работу", "требуется оператор",
    "памятник", "ритуальн", "надгроб",
    "мдф", "mdf", "дсп", "лдсп",
    "тендер", "44-фз", "223-фз", "госзакуп",
    "москв", "московск", "санкт-петербург", "спб", "екатеринбург",
    "генподряд", "оборотом от", "уличных светильников", "электромонтаж",
    "услуги фрезеровки", "выполним фрезеровку", "свой станок", "наш цех"
]

MAX_AGE_HOURS = 48
HISTORY_FILE = "history.txt"

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_history(seen):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        for item in list(seen)[-1500:]:
            f.write(item + "\n")

def detect_category(text):
    t = text.lower()
    if any(k in t for k in ["кассет", "композит", "акп", "алюкобонд", "входн"]):
        return "[Фасады и АКП]"
    if any(k in t for k in ["искусственн", "подоконник", "столешниц", "гибк", "согнут"]):
        return "[Акриловый камень]"
    if any(k in t for k in ["перегородк", "3d", "вывеск", "букв"]):
        return "[3D-декор и реклама]"
    return "[ЧПУ-раскрой / Фрезеровка]"

def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        return
    tg_api = ".".join(["api", "telegram", "org"])
    url = f"https://{tg_api}/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"Ошибка Telegram: {e}")

def is_relevant(text):
    t = text.lower()
    for stop in STOP_WORDS:
        if stop in t:
            return False
    has_action = any(root in t for root in ACTION_ROOTS)
    has_material = any(root in t for root in MATERIAL_ROOTS)
    return has_action and has_material

def check_channel(channel, seen):
    tg_host = ".".join(["t", "me"])
    url = f"https://{tg_host}/s/{channel}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
    except Exception:
        return []

    blocks = re.findall(
        r'data-post="([^"]+)".*?datetime="([^"]+)".*?class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        html,
        re.S
    )

    found = []
    now = datetime.now(timezone.utc)

    for post_id, dt_str, raw_text in blocks:
        link = f"https://{tg_host}/{post_id}"
        if link in seen:
            continue

        try:
            post_dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            if now - post_dt > timedelta(hours=MAX_AGE_HOURS):
                continue
        except Exception:
            pass

        clean_text = re.sub(r"<[^>]+>", " ", raw_text)
        clean_text = re.sub(r"\s+", " ", clean_text).strip()

        if is_relevant(clean_text):
            seen.add(link)
            cat = detect_category(clean_text)
            found.append((f"{cat} Telegram ({channel})", link, clean_text[:450]))

    return found

def check_vk(seen):
    if not VK_TOKEN:
        return []
    found = []
    now_ts = int(time.time())
    min_ts = now_ts - MAX_AGE_HOURS * 3600
    vk_api_host = ".".join(["api", "vk", "com"])
    vk_web_host = ".".join(["vk", "com"])
    vk_api = f"https://{vk_api_host}/method/newsfeed.search"

    for q in VK_QUERIES:
        params = urllib.parse.urlencode({
            "q": q,
            "count": 20,
            "start_time": min_ts,
            "access_token": VK_TOKEN,
            "v": "5.199"
        })
        try:
            req = urllib.request.Request(f"{vk_api}?{params}")
            raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
            data = json.loads(raw)
        except Exception as e:
            print(f"Ошибка VK ({q}): {e}")
            continue

        items = data.get("response", {}).get("items", [])
        for item in items:
            owner_id = item.get("owner_id")
            post_id = item.get("id")
            text = item.get("text", "")
            if not owner_id or not post_id or not text:
                continue

            link = f"https://{vk_web_host}/wall{owner_id}_{post_id}"
            if link in seen:
                continue

            clean_text = re.sub(r"\s+", " ", text).strip()
            if is_relevant(clean_text):
                seen.add(link)
                cat = detect_category(clean_text)
                found.append((f"{cat} ВКонтакте", link, clean_text[:450]))
        time.sleep(0.4)

    return found

def check_rss(feed_url, seen):
    try:
        req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
        xml_data = urllib.request.urlopen(req, timeout=20).read()
        root = ET.fromstring(xml_data)
    except Exception:
        return []

    found = []
    for item in root.findall(".//item"):
        title_el = item.find("title")
        desc_el = item.find("description")
        link_el = item.find("link")

        title = title_el.text if title_el is not None and title_el.text else ""
        desc = desc_el.text if desc_el is not None and desc_el.text else ""
        link = link_el.text.strip() if link_el is not None and link_el.text else ""

        if not link or link in seen:
            continue

        full_text = re.sub(r"<[^>]+>", " ", f"{title}. {desc}")
        full_text = re.sub(r"\s+", " ", full_text).strip()

        if is_relevant(full_text):
            seen.add(link)
            cat = detect_category(full_text)
            found.append((f"{cat} Лента заказов", link, full_text[:450]))

    return found

def main():
    seen = load_history()
    total = 0

    for ch in CHANNELS:
        for source, link, snippet in check_channel(ch, seen):
            msg = f"🔥 {source}:\n\n{snippet}\n\n🔗 Ссылка: {link}"
            send_telegram(msg)
            total += 1
            time.sleep(1)

    for source, link, snippet in check_vk(seen):
        msg = f"🔥 {source}:\n\n{snippet}\n\n🔗 Ссылка: {link}"
        send_telegram(msg)
        total += 1
        time.sleep(1)

    for feed in RSS_FEEDS:
        for source, link, snippet in check_rss(feed, seen):
            msg = f"🔥 {source}:\n\n{snippet}\n\n🔗 Ссылка: {link}"
            send_telegram(msg)
            total += 1
            time.sleep(1)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        send_telegram(f"✅ Проверка (Telegram + ВКонтакте) завершена. Новых заявок: {total}")

    save_history(seen)
    print(f"Проверка завершена. Найдено новых заявок: {total}")

if __name__ == "__main__":
    main()
