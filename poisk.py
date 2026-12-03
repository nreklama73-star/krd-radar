import os
import time
import urllib.request
import urllib.parse
from datetime import datetime
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAE_Go_ID0nGcuuvfrH-_L_QKVDe48-TDig"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

# Запросы ориентированы строго на поиск исполнителя клиентом (спрос, а не витрины магазинов)
SEARCH_GROUPS = {
    "Заказы на ЧПУ и Фасады": [
        '"Краснодар" ("нужна фрезеровка" OR "ищу фрезеровку" OR "кто фрезерует")',
        '"Краснодар" ("раскрой фанеры" OR "раскроить фанеру" OR "вырезать из фанеры")',
        '"Краснодар" ("фрезеровка композита" OR "раскрой АКП" OR "фасадные кассеты")',
        '"Краснодар" ("акриловый камень" OR "искусственный камень") ("нужно" OR "ищу" OR "кто делает")',
        '"Краснодар" ("3d фасады" OR "3д фасады" OR "вентфасад") ("нужен" OR "ищу" OR "требуется")',
        'site:t.me "Краснодар" ("кто сделает" OR "ищу мастера" OR "нужно вырезать") ("фанера" OR "пластик" OR "акрил" OR "композит")',
        'site:://vk.com "Краснодар" ("нужна фрезеровка" OR "ищу раскрой" OR "кто вырежет")'
    ],
    "Заказы на Изделия, Мебель и Подарки": [
        'site:t.me "Краснодар" ("кто сделает" OR "ищу мастера" OR "где заказать") ("из дерева" OR "из фанеры")',
        'site:t.me "Краснодар" ("ищу столяра" OR "нужен столяр" OR "столярная мастерская")',
        'site:t.me "Краснодар" ("складной стул" OR "складной стол" OR "менажницу") ("куплю" OR "ищу" OR "заказать")',
        'site:://vk.com "Краснодар" ("ищу мастера" OR "кто изготовит") ("дерево" OR "фанера" OR "подарок")'
    ]
}

# Обязательные слова-маркеры того, что человек ИЩЕТ исполнителя (спрос)
DEMAND_MARKERS = [
    'ищу', 'нужн', 'требует', 'кто сделает', 'кто может', 'кто занимается',
    'посоветуйте', 'подскажите', 'где заказать', 'куплю', 'вырезать', 'раскроить', 'фрезернуть'
]

# Тематические слова вашей мастерской
REQUIRED_TOPICS = [
    'фрезеровк', 'раскро', 'композит', 'акп', 'кассет', 'фанер', 'акрил', 'пвх',
    'оргстекл', 'чпу', 'камн', 'камен', 'вентфасад', 'вентилируем', 'фасад',
    'дерев', 'столяр', 'стул', 'стол', 'менажниц', 'шкатулк', 'коробк'
]

# Жёсткий отсев магазинов, витрин, цветов, сладостей, фитнеса и вакансий
STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'металл', 'сталь', 'лазер', 'плазма',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'швею', 'раскройщиц',
    'ремонт станков', 'купить станок', 'продам станок', 'стрип-пластик',
    'фитнес', 'клуб', 'массаж', 'тренажер', 'тренер', 'свою силу',
    'цветы', 'букет', 'шоколад', 'конфет', 'десерт', 'торт', 'моти', 'гипс', 'глина',
    'в наличии', 'каталог', 'прайс-лист', 'оказываем услуги', 'наше производство',
    'сеть салонов', 'приглашаю вас', 'бронь, покупка', 'исполнителей с отзывами',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024'
]

BAD_DOMAINS = [
    '://bing.com', 'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'uslugi.yandex.ru', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    '://vk.com', 'youtube.com', 'rutube.ru', 't.me/s/'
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
        encoded_text = urllib.parse.quote(message_text)
        base_url = "https://" + "api.telegram.org/bot" + TG_BOT_TOKEN + "/sendMessage"
        full_url = f"{base_url}?chat_id={TG_CHAT_ID}&text={encoded_text}"
        urllib.request.urlopen(full_url, timeout=15)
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

    if 'краснодар' not in text_lower and 'крд' not in text_lower:
        return False

    has_topic = any(topic in text_lower for topic in REQUIRED_TOPICS)
    has_demand = any(demand in text_lower for demand in DEMAND_MARKERS)

    return has_topic and has_demand

def search_orders():
    seen_urls = load_history()
    with DDGS() as ddgs:
        for category, queries in SEARCH_GROUPS.items():
            for query in queries:
                try:
                    results = ddgs.text(query, region='ru-ru', max_results=15)
                    if not results:
                        continue
                    for r in results:
                        url = r.get('href', '').strip()
                        title = r.get('title', '').strip()
                        body = r.get('body', '').strip()
                        full_text = f"{title} {body}"

                        if url and url not in seen_urls and is_valid_order(url, full_text):
                            seen_urls.add(url)
                            save_to_history(url)
                            tg_msg = (
                                f"[{category}] Краснодар:\n\n"
                                f"{title}\n\n"
                                f"{body[:230]}...\n\n"
                                f"Открыть: {url}"
                            )
                            send_telegram(tg_msg)
                            time.sleep(1.5)
                    time.sleep(2)
                except Exception:
                    time.sleep(3)

if __name__ == "__main__":
    search_orders()
