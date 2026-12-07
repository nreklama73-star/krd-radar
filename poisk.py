import os
import re
import time
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
from ddgs import DDGS

# ================= НАСТРОЙКИ =================
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "ВАШ_ТОКЕН_БОТА")
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "ВАШ_CHAT_ID")
VK_SERVICE_TOKEN = os.getenv("VK_SERVICE_TOKEN", "")

HISTORY_FILE = "sent_links.txt"

# Естественные поисковые запросы без жесткого site:vk.com, который режет DuckDuckGo
SEARCH_QUERIES = [
    "вк Краснодар ищу фрезеровка ЧПУ",
    "вк Краснодар ищу раскрой фанеры ПВХ",
    "вк Сочи ищу фрезеровка ЧПУ композит",
    "вк Краснодар ищу изготовление вывески",
    "вк Краснодар ищу фотозона декор",
    "site:t.me Краснодар фрезеровка ЧПУ",
    "site:t.me Краснодар раскрой фанеры ПВХ",
    "site:t.me Сочи фрезеровка композит АКП",
    "site:t.me Краснодар изготовление вывески",
    "youdo Краснодар фрезеровка раскрой",
    "avito Краснодар услуги фрезеровки ЧПУ требуется"
]

# Ключевые слова (достаточно совпадения хотя бы одного)
KEYWORDS = [
    "фрезеров", "раскро", "чпу", "фанер", "акрил", 
    "оргстекл", "композит", "акп", "вывеск", "буквы", 
    "короб", "фотозон", "декор", "резк"
]

# Города для фильтрации общих лент
CITIES = ["краснодар", "сочи", "новороссийск", "анапа", "геленджик", "туапсе", "армавир", "адыге"]

# Слова-исключения (явная реклама самих цехов)
STOP_WORDS = ["услуги фрезеровки от", "собственное производство", "наш цех", "прайс-лист на фрезеровку"]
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


def is_relevant(text, check_city=False):
    text_lower = text.lower()
    
    for stop in STOP_WORDS:
        if stop in text_lower:
            return False

    if not any(kw in text_lower for kw in KEYWORDS):
        return False

    if check_city and not any(city in text_lower for city in CITIES):
        return False

    return True


def check_fl_rss(history):
    """Чтение прямой XML-ленты заказов FL.ru"""
    found = 0
    checked = 0
    rss_url = "https://fl.ru"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }

    try:
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            xml_text = response.read().decode("utf-8", errors="ignore")
        
        # Очищаем возможные некорректные символы в XML
        xml_text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', xml_text)
        root = ET.fromstring(xml_text)

        for item in root.findall("./channel/item"):
            checked += 1
            title = item.findtext("title") or ""
            link = item.findtext("link") or ""
            desc = item.findtext("description") or ""
            full_text = f"{title}\n{desc}"

            if link and link not in history:
                if is_relevant(full_text, check_city=False):
                    msg = f"🔥 Новый заказ на FL.ru:\n\n{title}\n\n🔗 {link}"
                    send_telegram(msg)
                    save_to_history(link)
                    history.add(link)
                    found += 1
    except Exception as e:
        print(f"Ошибка чтения RSS FL.ru: {e}")

    return checked, found


def check_vk_api(history):
    """Прямой поиск по стенам ВКонтакте через API"""
    if not VK_SERVICE_TOKEN:
        return 0, 0

    found = 0
    checked = 0
    vk_queries = [
        "Краснодар фрезеровка",
        "Краснодар раскрой",
        "Краснодар вывеска",
        "Сочи фрезеровка"
    ]

    for q in vk_queries:
        params = urllib.parse.urlencode({
            "q": q,
            "count": 20,
            "access_token": VK_SERVICE_TOKEN,
            "v": "5.199"
        })
        url = f"https://vk.com?{params}"

        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            items = data.get("response", {}).get("items", [])
            for post in items:
                checked += 1
                owner_id = post.get("owner_id")
                post_id = post.get("id")
                text = post.get("text", "")
                link = f"https://vk.com{owner_id}_{post_id}"

                if link not in history and is_relevant(text, check_city=True):
                    short_text = text[:350] + ("..." if len(text) > 350 else "")
                    msg = f"📢 Пост ВКонтакте ({q}):\n\n{short_text}\n\n🔗 {link}"
                    send_telegram(msg)
                    save_to_history(link)
                    history.add(link)
                    found += 1
        except Exception as e:
            print(f"Ошибка VK API по запросу '{q}': {e}")
        
        time.sleep(0.5)

    return checked, found


def check_web_search(history):
    """Поиск через DuckDuckGo без жесткого лимита по времени"""
    found = 0
    checked = 0

    with DDGS() as ddgs:
        for query in SEARCH_QUERIES:
            print(f"Поиск по запросу: {query}")
            try:
                # Убрали timelimit='w', чтобы поисковик не возвращал пустоту
                results = list(ddgs.text(query, region="ru-ru", max_results=5))
                for r in results:
                    checked += 1
                    link = r.get("href", "")
                    title = r.get("title", "")
                    body = r.get("body", "")
                    full_text = f"{title} {body}"

                    if link and link not in history and is_relevant(full_text, check_city=False):
                        msg = f"🔎 Найдено в поиске:\n\n{title}\n{body[:250]}...\n\n🔗 {link}"
                        send_telegram(msg)
                        save_to_history(link)
                        history.add(link)
                        found += 1
            except Exception as e:
                print(f"Ошибка поиска '{query}': {e}")
            
            time.sleep(2)

    return checked, found


def main():
    now = datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] Запуск сканирования...")
    history = load_history()

    c1, f1 = check_fl_rss(history)
    c2, f2 = check_vk_api(history)
    c3, f3 = check_web_search(history)

    total_checked = c1 + c2 + c3
    total_found = f1 + f2 + f3
    print(f"Сканирование завершено. Проверено записей: {total_checked}, найдено новых заказов: {total_found}.")


if __name__ == "__main__":
    main()
