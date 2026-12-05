import os
import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from ddgs import DDGS

# Рекомендуется перевыпустить токен через @BotFather, так как он был опубликован в открытом виде
TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "Запросы фасадчиков и рекламщиков (Побережье и КРД)": [
        'site:vk.com Краснодар OR Сочи OR Анапа фрезеровка композит OR АКП',
        'site:vk.com Краснодар OR Геленджик OR Новороссийск ищу фрезеровка ЧПУ',
        'site:t.me Краснодар OR Сочи фасадчик OR композит OR АКП фрезеровка',
        'site:t.me Краснодар OR Анапа ищу вывеска OR объемные буквы OR раскрой'
    ],
    "Дизайнеры и декор для отелей (Юг)": [
        'site:vk.com Сочи OR Анапа OR Геленджик дизайнер ищу подрядчика декор OR мебель',
        'site:vk.com Краснодар дизайнер интерьера ищу ЧПУ OR столярка OR декор',
        'site:t.me Сочи OR Краснодар дизайнер ищу производство OR раскрой OR 3D'
    ],
    "Отели на ремонте к сезону (Побережье)": [
        'site:vk.com Анапа OR Геленджик OR Сочи отель OR гостиница ремонт OR обновление',
        'site:t.me Анапа OR Геленджик OR Сочи гостиница ремонт OR реконструкция'
    ],
    "Прямые заказы на YouDo (Край)": [
        'site:youdo.com Краснодар OR Сочи резка OR фрезеровка',
        'site:youdo.com Краснодар OR Анапа вывеска OR декор OR фасад'
    ]
}

REGION_MARKERS = [
    'краснодар', 'крд', 'krd', 'краснодарск', 'сочи', 'адлер', 'анапа', 'геленджик',
    'новороссийск', 'туапсе', 'лазаревск', 'джубг', 'кабардинк', 'динск', 'адыге'
]

TOPIC_WORDS = [
    'фанер', 'резк', 'раскро', 'фрезер', 'чпу', 'акрил', 'оргстекл', 'пвх', 'пластик', 'композит', 'акп',
    'декор', 'фотозон', 'вывеск', 'букв', 'табличк', 'стенд', 'кассет', 'фасад', 'ресепшен',
    'перегородк', 'панел', '3d', '3д', 'отель', 'гостиниц', 'ремонт', 'реконструкц', 'дизайнер'
]

CLIENT_INTENT_WORDS = [
    'ищу', 'нужен', 'нужна', 'нужны', 'требуется', 'посоветуйте',
    'подскажите', 'кто делает', 'кто может', 'кто вырежет', 'кто занимается',
    'заказать', 'подрядчик', 'производство', 'цех', 'ремонт', 'обновлен', 'реконструкц'
]

STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'резка плитки', 'резка керамогранита', 'черный металл', 'чермет', 'сварщик',
    'ремонт станков', 'купить станок', 'продам станок', 'пусконаладка', 'аренда станка',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'требуется швея', 'требуется фрезеровщик',
    'массаж', 'тренер', 'маникюр', 'наращивание', 'торт', 'моти',
    'мцу', 'отключение', 'водоснабжен', 'электроэнерг', 'штормовое', 'дтп', 'пробк',
    'администраци', 'губернатор', 'мэр', 'полици', 'прокуратур', 'суд',
    'тендер', '44-фз', '223-фз', 'аукцион', 'госзакупк',
    'собственное производство', 'гарантией', 'доставка и монтаж продукции',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025'
]

BAD_DOMAINS = [
    'avito.ru', 'youla.ru', 'profi.ru', 'uslugi.yandex.ru', 'glavsnab.net', 'mashport.ru',
    'zakupki.gov.ru', 'roseltorg.ru', 'b2b-center.ru', 'fabrikant.ru', 'rts-tender.ru', 'tektorg.ru',
    'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    'youtube.com', 'rutube.ru', 'lemanapro.ru', 'wildberries.ru', 'ozon.ru',
    'instagram.com', 'pikabu.ru', 'dzen.ru'
]

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_to_history(url):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")

def check_url_open_and_alive(url):
    try:
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                'Accept-Language': 'ru-RU,ru;q=0.9'
            }
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status not in (200, 301, 302):
                return False
            html = resp.read(150000).decode('utf-8', errors='ignore').lower()
            closed_markers = [
                'заказ закрыт', 'заказ находится в архиве', 'проект снят с публикации',
                'задание закрыто', 'задание отменено'
            ]
            if any(m in html for m in closed_markers):
                return False
            return True
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            return True
        return False
    except Exception:
        return False

def send_telegram(message_text):
    try:
        host = "api.telegram.org"
        path = "/bot" + TG_BOT_TOKEN.strip() + "/sendMessage"
        url = "https://" + host + path
        data = urllib.parse.urlencode({
            "chat_id": str(TG_CHAT_ID).strip(),
            "text": message_text,
            "disable_web_page_preview": "true"
        }).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                print("Успешно доставлено в Telegram!")
    except Exception as e:
        print(f"Ошибка Telegram: {e}")

def is_valid_order(url, text):
    url_lower = url.lower().rstrip('/')
    for bad in BAD_DOMAINS:
        if bad in url_lower:
            return False

    parsed = urllib.parse.urlparse(url_lower)
    if not parsed.path or parsed.path == '/':
        return False

    if 'youdo.com' in url_lower and not re.search(r'youdo\.com/t\d+', url_lower):
        return False

    if 'vk.com' in url_lower and not any(k in url_lower for k in ['wall-', 'wall', 'topic-']):
        return False

    text_lower = text.lower()
    for word in STOP_WORDS:
        if word in text_lower:
            return False

    has_region = any(reg in text_lower or reg in url_lower for reg in REGION_MARKERS)
    if not has_region:
        return False

    has_topic = any(topic in text_lower for topic in TOPIC_WORDS)
    if not has_topic:
        return False

    is_youdo_task = bool(re.search(r'youdo\.com/t\d+', url_lower))
    has_intent = any(intent in text_lower for intent in CLIENT_INTENT_WORDS)

    return is_youdo_task or has_intent

def check_fl_rss(seen_urls):
    found = 0
    checked = 0
    try:
        req = urllib.request.Request(
            "https://fl.ru",
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall('./channel/item'):
            checked += 1
            title = (item.findtext('title') or '').strip()
            link = (item.findtext('link') or '').strip()
            desc = re.sub(r'<[^>]+>', ' ', item.findtext('description') or '').strip()
            full_text = f"{title} {desc}".lower()

            if not link or link in seen_urls:
                continue
            if any(w in full_text for w in STOP_WORDS):
                continue

            cnc_triggers = ['чпу', 'фрезер', 'раскро', 'фанер', 'акрил', 'композит', 'вывеск', 'чертеж', '3d модел', '3д модел']
            if any(t in full_text for t in cnc_triggers):
                seen_urls.add(link)
                save_to_history(link)
                found += 1
                tg_msg = "[Заказ FL.ru]\n\n" + title + "\n\n" + desc[:280] + "...\n\nОткрыть: " + link
                send_telegram(tg_msg)
                time.sleep(1.2)
    except Exception as e:
        print(f"Ошибка чтения RSS FL.ru: {e}")
    return checked, found

def search_orders():
    msk_time = datetime.now(timezone(timedelta(hours=3)))
    print(f"\n[{msk_time.strftime('%H:%M:%S')} МСК] Запуск сканирования...")
    seen_urls = load_history()

    rss_checked, rss_found = check_fl_rss(seen_urls)
    found_count = rss_found
    checked_count = rss_checked

    for category, queries in SEARCH_GROUPS.items():
        for query in queries:
            print(f"Поиск по запросу: {query}")
            try:
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, region='ru-ru', timelimit='w', max_results=15))

                for res in results:
                    checked_count += 1
                    url = res.get('href', '').strip()
                    title = res.get('title', '').strip()
                    body = res.get('body', '').strip()
                    full_text = f"{title} {body}"

                    if not url or url in seen_urls:
                        continue

                    if not is_valid_order(url, full_text):
                        continue

                    if not check_url_open_and_alive(url):
                        continue

                    seen_urls.add(url)
                    save_to_history(url)
                    found_count += 1

                    tg_msg = (
                        f"[{category}]\n\n"
                        f"{title}\n\n"
                        f"{body[:300]}...\n\n"
                        f"Ссылка: {url}"
                    )
                    send_telegram(tg_msg)
                    time.sleep(1.5)

            except Exception as e:
                print(f"Ошибка при выполнении поиска '{query}': {e}")

            time.sleep(3)

    print(f"Сканирование завершено. Проверено записей: {checked_count}, найдено новых заказов: {found_count}.")

if __name__ == "__main__":
    CHECK_INTERVAL = 1800  # Интервал проверки в секундах (30 минут)

    print("Парсер заказов ЧПУ/фрезеровки запущен...")
    while True:
        try:
            search_orders()
        except Exception as e:
