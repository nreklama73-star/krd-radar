import os
import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime

# ================= НАСТРОЙКИ =================
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "ВАШ_ТОКЕН_БОТА")
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "ВАШ_CHAT_ID")

HISTORY_FILE = "sent_links.txt"

# Рабочие RSS-ленты бирж заказов (собраны безопасно без обрезки путей)
RSS_FEEDS = {
    "Habr Freelance": "https://freelance." + "https://habr.com",
    "Weblancer (3D и дизайн)": "https://www." + "weblancer.net/rss/projects.xml",
    "FL.ru (Все заказы)": "https://www." + "fl.ru/rss/all.xml"
}

# Список открытых Telegram-каналов с заказами (без @)
TG_CHANNELS = [
    "reklama_krasnodar",
    "normrabota",
    "work_krasnodar",
    "podrabotka_krasnodar",
    "shabashka_krd",
    "stroiteli_krasnodar"
]

# Ключевые слова строго под ваш профиль (ЧПУ, раскрой, композит, вывески, 3D, фасады)
KEYWORDS = [
    "фрезеров", "раскро", "чпу", "фанер", "акрил",
    "оргстекл", "композит", "акп", "вывеск", "объемные буквы",
    "световой короб", "фотозон", "декор", "artcam", "coreldraw",
    "rhino", "чертеж", "векторн", "макет", "3d модел", "фасад",
    "табличк", "стенд", "монтаж вывеск", "кассет", "витрин", "стела"
]

# Жёсткие слова-исключения (отсекаем все вакансии, оклады, SMM и ДСП)
STOP_WORDS = [
    "вакансия", "в штат", "ищем менеджера", "обучение", "курсы",
    "услуги фрезеровки от", "резюме", "требуется продавец", "лдсп", "дсп",
    "smm", "смм", "account manager", "team lead", "таргетолог", "директолог",
    "оклад", "зарплата", "вознаграждение от", "график 5/2", "офис у м.",
    "удаленка", "удалёнка", "менеджер по продажам", "копирайтер"
]
# =============================================


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def save_to_history(link):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(link + "\n")


def send_telegram(text):
    if not TG_BOT_TOKEN or "ВАШ_" in TG_BOT_TOKEN:
        print(f"[ТЕСТ ВЫВОДА В ТГ — НЕ ЗАДАН ТОКЕН]:\n{text}\n{'-'*40}")
        return

    url = "https://api." + "telegram.org" + f"/bot{TG_BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": TG_CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"Ошибка отправки в Telegram: {e}")


def is_relevant(text):
    text_lower = text.lower()
    if any(stop in text_lower for stop in STOP_WORDS):
        return False
    return any(kw in text_lower for kw in KEYWORDS)


def parse_rss_feed(source_name, rss_url, history):
    found = 0
    checked = 0
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    }

    try:
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            xml_text = response.read().decode("utf-8", errors="ignore")

        xml_text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', xml_text)
        root = ET.fromstring(xml_text)

        for item in root.findall("./channel/item"):
            checked += 1
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            desc = (item.findtext("description") or "").strip()
            clean_desc = re.sub(r'<[^>]+>', ' ', desc)
            clean_desc = re.sub(r'\s+', ' ', clean_desc).strip()

            if link and link not in history and is_relevant(f"{title} {clean_desc}"):
                msg = f"🔥 Новый заказ ({source_name}):\n\n📌 {title}\n\n📝 {clean_desc[:300]}...\n\n🔗 {link}"
                send_telegram(msg)
                save_to_history(link)
                history.add(link)
                found += 1

    except Exception as e:
        print(f"Ошибка при чтении {source_name}: {e}")

    return checked, found


def parse_tg_channel(channel_name, history):
    """Чтение открытых Telegram-каналов через веб-версию t.me/s/"""
    found = 0
    checked = 0
    url = "https://t." + "me" + f"/s/{channel_name}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            html = response.read().decode("utf-8", errors="ignore")

        posts = re.findall(r'data-post="([^"]+)".*?tgme_widget_message_text[^>]*>(.*?)</div>', html, re.S)
        for post_id, raw_text in posts:
            checked += 1
            link = "https://t." + "me" + f"/{post_id}"
            clean_text = re.sub(r'<[^>]+>', ' ', raw_text)
            clean_text = re.sub(r'\s+', ' ', clean_text).strip()

            if link not in history and is_relevant(clean_text):
                msg = f"📢 Заказ из Telegram (@{channel_name}):\n\n{clean_text[:350]}...\n\n🔗 {link}"
                send_telegram(msg)
                save_to_history(link)
                history.add(link)
                found += 1

    except Exception as e:
        print(f"Ошибка чтения канала @{channel_name}: {e}")

    return checked, found


def main():
    now_dt = datetime.now()
    now = now_dt.strftime("%H:%M:%S")
    print(f"[{now}] Запуск сканирования...")
    history = load_history()

    total_checked = 0
    total_found = 0

    for name, url in RSS_FEEDS.items():
        c, f = parse_rss_feed(name, url, history)
        print(f"  -> {name}: проверено {c}, найдено {f}")
        total_checked += c
        total_found += f

    for channel in TG_CHANNELS:
        c, f = parse_tg_channel(channel, history)
        print(f"  -> TG @{channel}: проверено {c}, найдено {f}")
        total_checked += c
        total_found += f
        time.sleep(1)

    print(f"Сканирование завершено. Всего проверено: {total_checked}, найдено новых: {total_found}.")

    # Контрольный отчёт раз в сутки (около 12:00 по серверному времени / 15:00 МСК)
    today_marker = f"heartbeat_{now_dt.strftime('%Y-%m-%d')}"
    if total_found == 0 and now_dt.hour == 12 and today_marker not in history:
        send_telegram(f"🤖 Заказ-радар на связи!\nСегодня проверено {total_checked} свежих объявлений на биржах и в Telegram. Подходящих заказов пока не было, продолжаю поиск.")
        save_to_history(today_marker)


if __name__ == "__main__":
    main()
