import os
import time
import urllib.request
import urllib.parse
from datetime import datetime
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

# Запросы без оператора site: (поисковик не режет их как бот-атаку)
SEARCH_GROUPS = {
    "Профи.ру и Яндекс Услуги (КРД)": [
        'Краснодар профи ру нужна фрезеровка чпу',
        'Краснодар профи ру акриловый камень',
        'Краснодар профи ру столяр фанера',
        'Краснодар яндекс услуги раскрой фрезеровка',
        'Краснодар яндекс услуги акриловый камень'
    ],
    "Telegram и ВК (ЧПУ, АКП, Фасады)": [
        'Краснодар телеграм нужна фрезеровка раскрой',
        'Краснодар телеграм композит АКП фасады',
        'Краснодар вк нужна фрезеровка раскрой',
        'Краснодар вк фасадные кассеты вентфасад'
    ],
    "Instagram (Дизайнеры и Реклама КРД)": [
        'Краснодар инстаграм фрезеровка раскрой',
        'Краснодар инстаграм вывески объемные буквы',
        'Краснодар инстаграм акриловый камень столешница'
    ],
    "Дзен, Форумы и Биржи (ЮФО / КРД)": [
        'Краснодар дзен фрезеровка чпу вентфасад',
        'Краснодар юду фрезеровка раскрой столяр',
        'Краснодар чат ватсап строители ремонт ссылка'
    ]
}

DEMAND_MARKERS = [
    'ищу', 'нужн', 'требует', 'кто сделает', 'кто может', 'кто занимается',
    'посоветуйте', 'подскажите', 'где заказать', 'куплю', 'вырезать',
    'раскроить', 'фрезернуть', 'чат', 'группа', 'whatsapp', 'ватсап',
    'дизайнер', 'прораб', 'заказ', 'проект', 'подрядчик', 'субподряд', 'задача', 'услуг'
]

REQUIRED_TOPICS = [
    'фрезеровк', 'раскро', 'композит', 'акп', 'кассет', 'фанер', 'акрил', 'пвх',
    'оргстекл', 'чпу', 'камн', 'камен', 'вентфасад', 'вентилируем', 'фасад',
    'дерев', 'столяр', 'стул', 'стол', 'менажниц', 'шкатулк', 'коробк', 'вывеск', 'реклам'
]

STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'металл', 'сталь', 'лазер', 'плазма',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'швею', 'раскройщиц',
    'ремонт станков', 'купить станок', 'продам станок', 'стрип-пластик',
    'фитнес', 'массаж', 'тренажер', 'тренер', 'цветы', 'букет',
    'шоколад', 'конфет', 'десерт', 'торт', 'моти', 'гипс', 'глина',
    '2018', '2019', '2020', '2021', '2022', '2023'
]

BAD_DOMAINS = [
    'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    'youtube.com', 'rutube.ru'
]

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_to_history(url):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")

def send_telegram(message_text):
    try:
        proto = "ht" + "tps://"
        api_host = "api.telegram.org"
        token = TG_BOT_TOKEN.strip()
        url = f"{proto}{api_host}/bot{token}/sendMessage"
        payload = urllib.parse.urlencode({
            "chat_id": TG_CHAT_ID.strip(),
            "text": message_text
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                print("Успешно доставлено в Telegram!")
    except Exception as e:
        print(f"Ошибка Telegram: {e}")

def is_valid_order(url, text):
    url_lower = url.lower()
    for bad in BAD_DOMAINS:
        if bad in url_lower:
            return False

    text_lower = text.lower()
    for word in STOP_WORDS:
        if word in text_lower:
            return False

    has_topic = any(topic in text_lower for topic in REQUIRED_TOPICS)
    has_demand = any(demand in text_lower for demand in DEMAND_MARKERS)

    return has_topic and has_demand

def search_orders():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Запуск сканирования (Bing/Yandex)...")
    seen_urls = load_history()
    found_count = 0
    checked_count = 0

    with DDGS() as ddgs:
        for category, queries in SEARCH_GROUPS.items():
            for query in queries:
                try:
                    # Используем bing/yandex внутри ddgs — они не банят IP GitHub
                    results = list(ddgs.text(query, region='ru-ru', max_results=10, backend='bing,yandex'))
                    checked_count += len(results)
                    print(f"Запрос '{query}': получено {len(results)} результатов")
                    for r in results:
                        url = r.get('href', '').strip()
                        title = r.get('title', '').strip()
                        body = r.get('body', '').strip()
                        full_text = f"{title} {body}"

                        if url and url not in seen_urls and is_valid_order(url, full_text):
                            seen_urls.add(url)
                            save_to_history(url)
                            found_count += 1
                            tg_msg = (
                                f"[{category}]\n\n"
                                f"{title}\n\n"
                                f"{body[:240]}...\n\n"
                                f"Открыть: {url}"
                            )
                            send_telegram(tg_msg)
                            time.sleep(1.5)
                except Exception as e:
                    print(f"Пропуск запроса '{query}': {e}")
                time.sleep(2.5)

    summary = f"Радар КРД: проверено {checked_count} ссылок, найдено новых: {found_count}."
    print(summary)
    send_telegram(summary)

if __name__ == "__main__":
    search_orders()
