import os
import time
import urllib.request
import urllib.parse
from datetime import datetime
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8tM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "Профи.ру и Яндекс Услуги (Заказы КРД)": [
        'site:profi.ru Краснодар фрезеровка раскрой чпу',
        'site:profi.ru Краснодар акриловый камень композит',
        'site:profi.ru Краснодар столяр изделия из дерева фанеры',
        'site:uslugi.yandex.ru Краснодар фрезеровка раскрой чпу',
        'site:uslugi.yandex.ru Краснодар столярные работы акриловый камень'
    ],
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
        'chat.whatsapp.com Краснодар строители ремонт',
        'chat.whatsapp.com Краснодар реклама вывески',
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
    'bing.com', 'googleadservices', 'yabs.yandex', 'doubleclick.net',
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
        api_host = "api.telegram.org"
        token = TG_BOT_TOKEN.strip()
        url = f"https://{api_host}/bot{token}/sendMessage"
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

def query_with_fallback(ddgs, query):
    for backend in ['auto', 'html', 'lite']:
        try:
            res = list(ddgs.text(query, region='ru-ru', max_results=12, backend=backend))
            if res:
                return res
        except Exception:
            time.sleep(2)
    return []

def search_orders():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Запуск расширенного сканирования...")
    seen_urls = load_history()
    found_count = 0
    checked_count = 0

    with DDGS() as ddgs:
        for category, queries in SEARCH_GROUPS.items():
            for query in queries:
                results = query_with_fallback(ddgs, query)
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
                time.sleep(4)

    summary = f"Радар КРД: проверено {checked_count} ссылок, найдено новых: {found_count}."
    print(summary)
    send_telegram(summary)

if __name__ == "__main__":
    search_orders()
