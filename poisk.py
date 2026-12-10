import os
import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or ""
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID") or os.environ.get("CHAT_ID") or ""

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

RSS_FEEDS = [
    "https://" + "profi.ru" + "/rss/krasnodar/remont/",
    "https://" + "www.remontnik.ru" + "/krasnodar/orders/rss/"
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
    "генподряд", "оборотом от", "уличных светильников", "электромонтаж"
]

MAX_AGE_HOURS = 168
HISTORY_FILE = "history.txt"

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_history(seen):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        for item in list(seen)[-1000:]:
            f.write(item + "\n")

def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("ОШИБКА: Пустой BOT_TOKEN или CHAT_ID!")
        return False
    base = "https://" + "api.telegram.org" + "/bot"
    url = base + BOT_TOKEN + "/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data)
        res = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
        print("Успешная отправка в Telegram:", res[:120])
        return True
    except Exception as e:
        print(f"ОШИБКА TELEGRAM: {e}")
        return False

def is_relevant(text):
    t = text.lower()
    for stop in STOP_WORDS:
        if stop in t:
            return False
    has_action = any(root in t for root in ACTION_ROOTS)
    has_material = any(root in t for root in MATERIAL_ROOTS)
    return has_action and has_material

def check_channel(channel, seen):
    prefix = "https://" + "t.me" + "/s/"
    url = prefix + channel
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
        post_prefix = "https://" + "t.me" + "/"
        link = post_prefix + post_id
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
            found.append((f"Telegram ({channel})", link, clean_text[:450]))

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
            found.append(("Лента заказов Краснодар", link, full_text[:450]))

    return found

def main():
    seen = load_history()
    total = 0

    for ch in CHANNELS:
        for source, link, snippet in check_channel(ch, seen):
            msg = f"🔥 Новый заказ [{source}]:\n\n{snippet}\n\n🔗 Ссылка: {link}"
            send_telegram(msg)
            total += 1
            time.sleep(1)

    for feed in RSS_FEEDS:
        for source, link, snippet in check_rss(feed, seen):
            msg = f"🔥 Новый заказ [{source}]:\n\n{snippet}\n\n🔗 Ссылка: {link}"
            send_telegram(msg)
            total += 1
            time.sleep(1)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        send_telegram(f"✅ Тест связи: радар работает исправно. Найдено новых заявок: {total}")

    save_history(seen)
    print(f"Проверка завершена. Найдено новых заявок: {total}")

if __name__ == "__main__":
    main()
