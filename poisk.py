import os
import time
import urllib.request
import urllib.parse
from datetime import datetime
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAE_Go_ID0nGcuuvfrH-_L_QKVDe48-TDig"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "ЧПУ и Фасады": [
        'site:t.me "Краснодар" нужна фрезеровка',
        'site:t.me "Краснодар" ищу фрезеровку',
        'site:t.me "Краснодар" раскрой фанеры',
        'site:t.me "Краснодар" композит АКП',
        'site:t.me "Краснодар" вентфасад',
        'site:t.me "Краснодар" 3d фасад',
        'site:t.me "Краснодар" акриловый камень',
        'site:://vk.com "Краснодар" нужна фрезеровка чпу',
        'site:://vk.com "Краснодар" фрезеровка композита АКП',
        'site:://vk.com "Краснодар" фасадные кассеты',
        '"Краснодар" ("нужна фрезеровка" OR "ищу раскрой" OR "требуется фрезеровка") -услуги -исполнители'
    ],
    "Изделия, Мебель и Подарки": [
        'site:t.me "Краснодар" складной стул фанера',
        'site:t.me "Краснодар" складной стол на заказ',
        'site:t.me "Краснодар" подарки из дерева на заказ',
        'site:t.me "Краснодар" изделия из фанеры на заказ',
        'site:t.me "Краснодар" менажница посуда из дерева на заказ',
        'site:t.me "Краснодар" декор для интерьера на заказ',
        'site:://vk.com "Краснодар" складной стул дерево фанера',
        'site:://vk.com "Краснодар" изготовление подарков из дерева фанеры',
        'site:://vk.com "Краснодар" столярная мастерская на заказ'
    ]
}

REQUIRED_TOPICS = [
    'фрезеровк', 'раскрой', 'раскроя', 'композит', 'акп', 'кассет',
    'фанер', 'акрил', 'пвх', 'оргстекл', 'чпу',
    'акрилового камн', 'искусственного камн', 'вентфасад', 'вентилируем', '3d фасад', '3д фасад',
    'складн', 'стул', 'стол', 'подар', 'сувенир', 'менажниц', 'декор', 'издели', 'мастерск'
]

STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'металл', 'сталь', 'лазер', 'плазма',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'швею', 'раскройщиц',
    'ремонт станков', 'ремонтируем станки', 'купить станок', 'продам станок',
    'стрип-пластик', 'печатн', 'исполнителей с отзывами', 'на карте', 'прайс-лист', 'оказываем услуги',
    'фитнес', 'клуб', 'массаж', 'тренажер', 'тренер', 'свою силу',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024'
]

BAD_DOMAINS = [
    '://bing.com', 'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'uslugi.yandex.ru', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    '://vk.com', 'youtube.com', 'rutube.ru'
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
    return any(topic in text_lower for topic in REQUIRED_TOPICS)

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
