import os
import time
import urllib.request
import urllib.parse
from datetime import datetime
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "Срочный спрос в ВК и Telegram (КРД)": [
        'Краснодар "нужна фрезеровка" OR "нужен раскрой" vk',
        'Краснодар "ищу фрезеровку" OR "кто фрезерует" vk',
        'Краснодар "раскрой АКП" OR "фрезеровка композита" заказать',
        'Краснодар "акриловый камень" "нужна" OR "ищу" vk',
        'Краснодар "нужен столяр" OR "ищу столяра" vk',
        'Краснодар "вырезать из фанеры" OR "раскроить фанеру" vk'
    ],
    "Форумы и сообщества строителей/рекламы": [
        'Краснодар форум "нужна фрезеровка" OR "где раскроить"',
        'Краснодар чат ватсап строителей дизайнеров ссылка',
        'Краснодар "ищу подрядчика" вентфасад композит',
        'Краснодар "нужны объемные буквы" OR "вывеску заказать" форум'
    ]
}

DEMAND_MARKERS = [
    'ищу', 'нужн', 'требует', 'кто сделает', 'кто может', 'кто занимается',
    'посоветуйте', 'подскажите', 'где заказать', 'куплю', 'вырезать',
    'раскроить', 'фрезернуть', 'чат', 'группа', 'whatsapp', 'ватсап',
    'дизайнер', 'прораб', 'заказ', 'проект', 'подрядчик', 'субподряд'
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
    'исполнителей с отзывами', 'специалистов и организации', 'выбирайте лучших',
    'предлагает услуги', 'оказываем услуги', 'собственное производство',
    'в наличии на складе', 'купить фанеру', 'доставка от 1 дня',
    '2018', '2019', '2020', '2021', '2022', '2023'
]

BAD_DOMAINS = [
    'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    'youtube.com', 'rutube.ru', 'avito.ru', 'lemanapro.ru',
    '/category', '/geo-ksdr/', '/catalogue/', '/catalog/', 'uslugi.yandex.ru'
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
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Запуск сканирования...")
    seen_urls = load_history()
    found_count = 0
    checked_count = 0

    with DDGS() as ddgs:
        for category, queries in SEARCH_GROUPS.items():
            for query in queries:
                try:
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
