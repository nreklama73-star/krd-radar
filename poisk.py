import os
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime

# ================= НАСТРОЙКИ =================
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "ВАШ_ТОКЕН_БОТА")
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "ВАШ_CHAT_ID")

HISTORY_FILE = "sent_links.txt"

# Прямые рабочие RSS-ленты заказов (не блокируются на GitHub)
RSS_FEEDS = {
    "FL.ru": "https://fl.ru",
    "Freelance.ru": "https://freelance.ru",
    "Habr Freelance": "https://habr.com",
    "Weblancer": "https://weblancer.net"
}

# Ключевые слова под ваш профиль (ЧПУ, раскрой, 3D, вывески, макеты)
KEYWORDS = [
    "фрезеров", "раскро", "чпу", "фанер", "акрил", 
    "оргстекл", "композит", "акп", "вывеск", "объемные буквы", 
    "световой короб", "фотозон", "декор", "artcam", "coreldraw", 
    "rhino", "чертеж", "вектор", "макет", "3d модел", "фасад"
]

# Слова-исключения
STOP_WORDS = ["вакансия", "в штат", "ищем менеджера", "обучение", "курсы"]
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
        print(f"[ТЕСТ ВЫВОДА В ТГ]:\n{text}\n{'-'*40}")
        return

    url = f"https://telegram.org{TG_BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": TG_CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=10)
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
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8"
    }

    try:
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            raw_bytes = response.read()
        
        xml_text = raw_bytes.decode("utf-8", errors="ignore")
        # Проверяем, что пришел действительно XML, а не HTML-заглушка
        if "<rss" not in xml_text and "<feed" not in xml_text:
            print(f"[{source_name}] Сайт вернул HTML вместо RSS (защита от ботов).")
            return 0, 0

        # Удаляем битые управляющие символы, вызывающие ошибку invalid token
        xml_text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', xml_text)
        root = ET.fromstring(xml_text)

        items = root.findall("./channel/item")
        for item in items:
            checked += 1
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            desc = (item.findtext("description") or "").strip()
            # Очищаем описание от HTML-тегов
            clean_desc = re.sub(r'<[^>]+>', ' ', desc)
            clean_desc = re.sub(r'\s+', ' ', clean_desc).strip()

            full_text = f"{title} {clean_desc}"

            if link and link not in history and is_relevant(full_text):
                msg = f"🔥 Новый заказ ({source_name}):\n\n📌 {title}\n\n📝 {clean_desc[:300]}...\n\n🔗 {link}"
                send_telegram(msg)
                save_to_history(link)
                history.add(link)
                found += 1

    except Exception as e:
        print(f"Ошибка при чтении {source_name}: {e}")

    return checked, found


def main():
    now = datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] Запуск сканирования лент заказов...")
    history = load_history()

    total_checked = 0
    total_found = 0

    for name, url in RSS_FEEDS.items():
        c, f = parse_rss_feed(name, url, history)
        print(f"  -> {name}: проверено {c}, найдено {f}")
        total_checked += c
        total_found += f

    print(f"Сканирование завершено. Всего проверено: {total_checked}, найдено новых: {total_found}.")


if __name__ == "__main__":
    main()
