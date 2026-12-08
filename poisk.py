import os
import re
import time
import urllib.request
import urllib.parse
from datetime import datetime

# ================= НАСТРОЙКИ =================
RAW_TOKEN = os.getenv("TG_BOT_TOKEN", "").strip()
TG_BOT_TOKEN = RAW_TOKEN[3:] if RAW_TOKEN.lower().startswith("bot") else RAW_TOKEN
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "").strip()

HISTORY_FILE = "sent_links.txt"

# Проверенные живые открытые Telegram-каналы с заказами и объявлениями (без @)
TG_CHANNELS = [
    "reklama_krasnodar",
    "podrabotka_krasnodar",
    "shabashka_krd",
    "rabota_krd_23",
    "krasnodar_rabota_podrabotka",
    "vakansii_krasnodar_krd",
    "normrabota",
    "freelance_habr",
    "kwork_official",
    "youdo_official",
    "fl_ru_official",
    "design_hunters",
    "cg_freelance",
    "arch_vakansii"
]

# Ключевые слова под ваш профиль (ЧПУ, раскрой, композит, вывески, 3D, фасады, чертежи)
KEYWORDS = [
    "фрезеров", "раскро", "чпу", "фанер", "акрил",
    "оргстекл", "композит", "акп", "вывеск", "объемные буквы",
    "световой короб", "фотозон", "декор", "artcam", "coreldraw",
    "rhino", "чертеж", "векторн", "макет", "3d модел", "фасад",
    "табличк", "стенд", "монтаж вывеск", "кассет", "витрин", "стела",
    "наружн", "баннер", "печать и резк", "плоттер", "лазерн", "полистирол",
    "светодиодн", "облицовк", "3d панел", "интерьерн"
]

# Жёсткие слова-исключения (отсекаем конкурентов, офисные вакансии, SMM и ДСП)
STOP_WORDS = [
    "в штат", "ищем менеджера", "обучение", "курсы",
    "услуги фрезеровки", "предлагаем услуги", "наш цех", "собственное производство",
    "резюме", "требуется продавец", "лдсп", "дсп", "smm", "смм",
    "account manager", "team lead", "таргетолог", "оклад", "зарплата",
    "график 5/2", "офис у м.", "удаленка", "удалёнка", "копирайтер",
    "промоутер", "курьер", "водитель", "грузчик", "уборщиц"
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
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print(f"[ОШИБКА: НЕ ЗАДАНЫ СЕКРЕТЫ TG_BOT_TOKEN или TG_CHAT_ID]:\n{text}\n{'-'*40}")
        return False

    url = "https://api." + "telegram" + ".org" + f"/bot{TG_BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": TG_CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=15)
        print("  [OK] Сообщение успешно отправлено в Telegram!")
        return True
    except Exception as e:
        print(f"  [ОШИБКА ОТПРАВКИ В TELEGRAM]: {e}")
        return False

def is_relevant(text):
    text_lower = text.lower()
    if any(stop in text_lower for stop in STOP_WORDS):
        return False
    return any(kw in text_lower for kw in KEYWORDS)

def parse_tg_channel(channel_name, history):
    """Чтение открытых Telegram-каналов через веб-версию"""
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
                msg = f"📢 Заказ из Telegram (@{channel_name}):\n\n{clean_text[:380]}...\n\n🔗 {link}"
                if send_telegram(msg):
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

    for channel in TG_CHANNELS:
        c, f = parse_tg_channel(channel, history)
        print(f"  -> TG @{channel}: проверено {c}, найдено {f}")
        total_checked += c
        total_found += f
        time.sleep(1)

    print(f"Сканирование завершено. Всего проверено: {total_checked}, найдено новых: {total_found}.")

    # Контрольный отчёт раз в сутки (в 15:00 по Москве)
    today_marker = f"heartbeat_{now_dt.strftime('%Y-%m-%d')}"
    if total_found == 0 and now_dt.hour == 12 and today_marker not in history:
        if send_telegram(f"🤖 Заказ-радар на связи!\nСегодня проверено {total_checked} свежих объявлений в Telegram. Подходящих заказов пока не было, продолжаю поиск."):
            save_to_history(today_marker)

if __name__ == "__main__":
    main()
