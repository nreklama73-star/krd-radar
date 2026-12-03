import os
import time
import urllib.request
import urllib.parse
from datetime import datetime
from ddgs import DDGS

# Вставьте сюда ваш новый токен, если перевыпустили его в @BotFather
TG_BOT_TOKEN = "9133427284:AAE_Go_ID0nGcuuvfrH-_L_QKVDe48-TDig"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "ЧПУ, АКП и Фасады (Телеграм и ВК)": [
        'site:t.me Краснодар нужна фрезеровка раскрой',
        'site:t.me Краснодар фрезеровка композита АКП',
        'site:t.me Краснодар акриловый камень заказать',
        'site:vk.com Краснодар фрезеровка раскрой заказать',
        'site:vk.com Краснодар фасадные кассеты вентфасад'
    ],
    "Instagram (Дизайнеры, Реклама, Ремонт КРД)": [
        'site:instagram.com Краснодар фрезеровка раскрой',
        'site:instagram.com Краснодар вывески объемные буквы',
        'site:instagram.com Краснодар акриловый камень столешница',
        'site:instagram.com Краснодар дизайн интерьера ремонт'
    ],
    "Яндекс Дзен и Строительные форумы": [
        'site:dzen.ru Краснодар фрезеровка раскрой чпу',
        'site:dzen.ru Краснодар вентфасад композитные панели',
        'site:forumhouse.ru Краснодар фрезеровка раскрой',
        'site:mastergrad.com Краснодар столяр фрезеровка'
    ],
    "Ссылки на чаты WhatsApp (Строители/Реклама КРД)": [
        '://whatsapp.com Краснодар строители ремонт',
        '://whatsapp.com Краснодар реклама вывески',
        'Краснодар чат ватсап строителей дизайнеров ссылка'
    ],
    "Столярка, Мебель и Биржи (YouDo)": [
        'site:t.me Краснодар ищу столяра мастерская',
        'site:t.me Краснодар заказать из фанеры дерева',
        'site:vk.com Краснодар ищу мастера дерево фанера',
        'site:youdo.com Краснодар фрезеровка раскрой столяр'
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

# Оставляем только реальный мусор и запрещённые материалы (МДФ, ЛДСП, металл, лазер, плазма)
STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'металл', 'сталь', 'лазер', 'плазма',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'швею', 'раскройщиц',
    'ремонт станков', 'купить станок', 'продам станок', 'стрип-пластик',
    'фитнес', 'массаж', 'тренажер', 'тренер', 'цветы', 'букет',
    'шоколад', 'конфет', 'десерт', 'торт', 'моти', 'гипс', 'глина',
    '2018', '2019', '2020', '2021', '2022', '2023'
]

BAD_DOMAINS = [
    'bing.com', 'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'uslugi.yandex.ru', 'jsprav.ru',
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
        encoded_text = urllib.parse.quote(message_text)
        base_url = f"https://telegram.org{TG_BOT_TOKEN}/sendMessage"
        full_url = f"{base_url}?chat_id={TG_CHAT_ID}&text={encoded_text}"
        urllib.request.urlopen(full_url, timeout=15)
        print("Отправлено в Telegram!")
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
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Запуск расширенного сканирования...")
    seen_urls = load_history()
    found_count = 0
    checked_count = 0

    with DDGS() as ddgs:
        for category, queries in SEARCH_GROUPS.items():
            for query in queries:
                try:
                    results = list(ddgs.text(query, region='ru-ru', max_results=12))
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
                                f"🔥 [{category}]\n\n"
                                f"{title}\n\n"
                                f"{body[:240]}...\n\n"
                                f"🔗 Открыть: {url}"
                            )
                            send_telegram(tg_msg)
                            time.sleep(1.5)
                    time.sleep(2)
                except Exception as e:
                    print(f"Ошибка при поиске '{query}': {e}")
                    time.sleep(3)

    summary = f"📡 Радар КРД: проверено {checked_count} ссылок, найдено новых: {found_count}."
    print(summary)
    send_telegram(summary)

if __name__ == "__main__":
    search_orders()
