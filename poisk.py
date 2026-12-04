import os
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "Срочный спрос в ВК и Telegram (КРД)": [
        'Краснодар фрезеровка ЧПУ ищу OR нужна OR кто сделает vk',
        'Краснодар раскрой фанеры OR пластика OR ПВХ ищу OR нужен vk',
        'Краснодар раскрой АКП OR фрезеровка композита заказать OR ищу',
        'Краснодар акриловый камень столешница OR мойка ищу OR посоветуйте vk',
        'Краснодар столярная мастерская OR столяр ищу OR нужен заказ vk',
        'site:t.me Краснодар фрезеровка OR раскрой OR композит OR фанера OR камень',
        'site:t.me Краснодар дизайн интерьера OR ремонт подрядчик OR столяр'
    ],
    "Форумы, чаты строителей и рекламы (КРД)": [
        'Краснодар форум где раскроить OR фрезернуть фанеру OR пластик',
        'Краснодар чат телеграм OR ватсап строителей OR дизайнеров ссылка',
        'Краснодар вентфасад композит кассеты ищу подрядчика OR монтажников',
        'Краснодар наружная реклама вывеска объемные буквы ищу подрядчика',
        'Краснодар изготовление мебели из массива OR фанеры ищу мастера'
    ]
}

DEMAND_MARKERS = [
    'ищу', 'нужн', 'требует', 'кто сделает', 'кто может', 'кто занимается',
    'посоветуйте', 'подскажите', 'где раскроить', 'где фрезернуть', 'вырезать',
    'раскроить', 'фрезернуть', 'чат', 'группа', 'whatsapp', 'ватсап', 'телеграм',
    'дизайнер', 'прораб', 'подрядчик', 'субподряд', 'тендер', 'заказчик', 'проект'
]

REGION_MARKERS = [
    'краснодар', 'крд', 'krd', 'краснодарск', 'юфо', 'динск', 'яблоновск', 'адыге'
]

REQUIRED_TOPICS = [
    'фрезеровк', 'раскро', 'композит', 'акп', 'кассет', 'фанер', 'акрил', 'пвх',
    'оргстекл', 'чпу', 'камн', 'камен', 'столешниц', 'вентфасад', 'вентилируем', 'фасад',
    'дерев', 'массив', 'столяр', 'стул', 'стол', 'менажниц', 'шкатулк', 'коробк', 'вывеск', 'реклам'
]

STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'металл', 'сталь', 'лазер', 'плазма', 'линолеум',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'швею', 'раскройщиц',
    'ремонт станков', 'купить станок', 'продам станок', 'стрип-пластик',
    'фитнес', 'массаж', 'тренажер', 'тренер', 'цветы', 'букет', 'черепушку',
    'шоколад', 'конфет', 'десерт', 'торт', 'моти', 'гипс', 'глина',
    'исполнителей с отзывами', 'специалистов и организации', 'выбирайте лучших',
    'предлагает услуги', 'оказываем услуги', 'собственное производство',
    'наша компания', 'мы предлагаем', 'рассчитаем стоимость', 'выезд на замер',
    'опыт работы', 'наличный и безналичный', 'под ключ', 'вырезаем', 'изготавливаем',
    'в наличии на складе', 'купить фанеру', 'доставка от 1 дня', 'прайс',
    'руб/м', 'р/м', '₽ / метр', 'от 50 ₽', 'от 100 ₽', 'от 1 000 ₽',
    '+7 (495)', '+7(495)', 'в москве', 'санкт-петербург', 'нижнего новгорода',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024'
]

BAD_DOMAINS = [
    'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'uslugi.yandex.ru', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    'youtube.com', 'rutube.ru', 'avito.ru', 'lemanapro.ru',
    'instagram.com', 'pikabu.ru', 'nn.ru', 'facade.ru', 'ventfasady.ru',
    '://vk.com', '/category', '/geo-ksdr/', '/catalogue/', '/catalog/'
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
            "text": message_text,
            "disable_web_page_preview": "true"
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

    has_region = any(reg in text_lower or reg in url_lower for reg in REGION_MARKERS)
    has_topic = any(topic in text_lower for topic in REQUIRED_TOPICS)
    has_demand = any(demand in text_lower for demand in DEMAND_MARKERS)

    return has_region and has_topic and has_demand

def search_orders():
    msk_time = datetime.now(timezone(timedelta(hours=3)))
    print(f"\n[{msk_time.strftime('%H:%M:%S')} МСК] Запуск сканирования...")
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
    if found_count > 0:
        send_telegram(summary)

if __name__ == "__main__":
    search_orders()
