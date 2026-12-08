import os
import re
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime

# ================= НАСТРОЙКИ =================
RAW_TOKEN = os.getenv("TG_BOT_TOKEN", "").strip()
TG_BOT_TOKEN = RAW_TOKEN[3:] if RAW_TOKEN.lower().startswith("bot") else RAW_TOKEN
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "").strip()
VK_TOKEN = os.getenv("VK_TOKEN", "").strip()

HISTORY_FILE = "sent_links.txt"

# Прямые поисковые запросы горячего спроса по всему ВКонтакте (посты за последние сутки)
VK_SEARCH_QUERIES = [
    "фрезеровка краснодар",
    "раскрой чпу краснодар",
    "резка композита краснодар",
    "акп фрезеровка краснодар",
    "резка акрила пвх краснодар",
    "изготовить вывеску краснодар",
    "ищу фрезеровщика краснодар"
]

# Проверенные открытые Telegram-каналы Краснодара и заказов (без @)
TG_CHANNELS = [
    "reklama_krasnodar",
    "normrabota",
    "podrabotka_krasnodar",
    "shabashka_krd",
    "krasnodar_rabota_podrabotka",
    "krd_rabota_podrabotka",
    "rabota_krasnodar_vakansii_1"
]

# Ключевые слова под ваш профиль (ЧПУ, раскрой, композит, вывески, 3D, фасады)
KEYWORDS = [
    "фрезеров", "раскро", "чпу", "фанер", "акрил",
    "оргстекл", "композит", "акп", "вывеск", "объемные буквы",
    "световой короб", "фотозон", "декор", "artcam", "coreldraw",
    "rhino", "чертеж", "векторн", "макет", "3d модел", "фасад",
    "табличк", "стенд", "монтаж вывеск", "кассет", "витрин", "стела"
]

# Жёсткие слова-исключения (отсекаем конкурентов, вакансии в штат, SMM и ДСП)
STOP_WORDS = [
    "вакансия", "в штат", "ищем менеджера", "обучение", "курсы",
    "услуги фрезеровки", "предлагаем услуги", "наш цех", "собственное производство",
    "резюме", "требуется продавец", "лдсп", "дсп", "smm", "смм",
    "account manager", "team lead", "таргетолог", "оклад", "зарплата",
    "график 5/2", "офис у м.", "удаленка", "удалёнка", "копирайтер"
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
        print(f"[ОШИБКА: НЕ ЗАДАНЫ СЕКРЕТЫ TG_BOT_TOKEN или TG_CHAT_ID В GITHUB]:\n{text}\n{'-'*40}")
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

def parse_habr_html(history):
    """Чтение свежих заказов напрямую со страницы Хабр Фриланс"""
    found = 0
    checked = 0
    base_url = "https://freelance." + "habr" + ".com"
    url = base_url + "/tasks"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    }

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            html = response.read().decode("utf-8", errors="ignore")

        tasks = re.findall(r'<a[^>]+href="(/tasks/\d+)"[^>]*>(.*?)</a>', html, re.S)
        for path, raw_title in tasks:
            title = re.sub(r'<[^>]+>', ' ', raw_title)
            title = re.sub(r'\s+', ' ', title).strip()
            if not title or len(title) < 5:
                continue
            checked += 1
            link = base_url + path

            if link not in history and is_relevant(title):
                msg = f"🔥 Новый заказ (Habr Freelance):\n\n📌 {title}\n\n🔗 {link}"
                if send_telegram(msg):
                    save_to_history(link)
                    history.add(link)
                    found += 1

    except Exception as e:
        print(f"Ошибка при чтении Habr Freelance: {e}")

    return checked, found

def search_vk_posts(history):
    """Поиск свежих постов с запросами заказчиков по всему ВКонтакте (за последние 24 часа)"""
    if not VK_TOKEN:
        print("  -> VK Поиск: пропущен (не задан секрет VK_TOKEN в настройках GitHub)")
        return 0, 0

    found = 0
    checked = 0
    start_time = int(time.time()) - 86400

    for q in VK_SEARCH_QUERIES:
        params = urllib.parse.urlencode({
            "q": q,
            "count": 20,
            "start_time": start_time,
            "access_token": VK_TOKEN,
            "v": "5.199"
        })
        url = "https://api." + "vk" + ".com/method/newsfeed.search?" + params

        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode("utf-8"))

            if "error" in data:
                print(f"  [ОШИБКА VK API по запросу '{q}']: {data['error'].get('error_msg')}")
                continue

            items = data.get("response", {}).get("items", [])
            for post in items:
                checked += 1
                owner_id = post.get("owner_id")
                post_id = post.get("id")
                text = post.get("text", "").strip()
                link = "https://vk" + f".com/wall{owner_id}_{post_id}"

                if text and link not in history and not any(stop in text.lower() for stop in STOP_WORDS):
                    msg = f"🎯 Горячий запрос в ВК (по фразе «{q}»):\n\n{text[:380]}...\n\n🔗 {link}"
                    if send_telegram(msg):
                        save_to_history(link)
                        history.add(link)
                        found += 1

        except Exception as e:
            print(f"Ошибка поиска ВК по '{q}': {e}")

        time.sleep(0.5)

    return checked, found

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
                msg = f"📢 Заказ из Telegram (@{channel_name}):\n\n{clean_text[:350]}...\n\n🔗 {link}"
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

    # Отправляем тестовое сообщение до тех пор, пока оно реально не дойдёт в Telegram
    if "bot_connected_v3" not in history:
        if send_telegram("✅ Заказ-радар подключён к вашему Telegram! Теперь все свежие заказы будут приходить прямо в этот чат."):
            save_to_history("bot_connected_v3")

    total_checked = 0
    total_found = 0

    c_habr, f_habr = parse_habr_html(history)
    print(f"  -> Habr Freelance: проверено {c_habr}, найдено {f_habr}")
    total_checked += c_habr
    total_found += f_habr

    c_vk, f_vk = search_vk_posts(history)
    print(f"  -> VK Поиск по стенам: проверено {c_vk}, найдено {f_vk}")
    total_checked += c_vk
    total_found += f_vk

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
        if send_telegram(f"🤖 Заказ-радар на связи!\nСегодня проверено {total_checked} свежих объявлений. Подходящих заказов пока не было, продолжаю поиск."):
            save_to_history(today_marker)

if __name__ == "__main__":
    main()
