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
    "Новогодний декор и фотозоны (КРД)": [
        'Краснодар новогодние фигуры из фанеры пластика заказать',
        'Краснодар вырезать снежинки фигуры из фанеры ПВХ ЧПУ',
        'Краснодар новогодняя фотозона оформление витрин подрядчик',
        'Краснодар новогодний декор для офиса школы садика заказать',
        'Краснодар подарочные коробки из фанеры на заказ опт'
    ],
    "Срочный раскрой ЧПУ и реклама (КРД)": [
        'Краснодар фрезеровка ЧПУ фанера ПВХ акрил срочно',
        'Краснодар раскрой пластика композита оргстекла цена',
        'Краснодар объемные буквы световой короб изготовление подрядчик',
        'Краснодар столярная мастерская менажницы доски опт',
        'Краснодар акриловый камень столешница изготовление'
    ],
    "Чаты и группы заказов (КРД)": [
        'Краснодар чат дизайнеров декораторов телеграм',
        'Краснодар чат рекламщиков производство телеграм',
        'Краснодар чат строителей прорабов телеграм',
        'Краснодар родительский чат школа садик подарки'
    ]
}

REGION_MARKERS = [
    'краснодар', 'крд', 'krd', 'краснодарск', 'юфо', 'динск', 'яблоновск', 'адыге'
]

REQUIRED_TOPICS = [
    'новогодн', 'снежинк', 'фотозон', 'фигур', 'декор', 'витрин', 'подарочн', 'коробк',
    'фрезеровк', 'раскро', 'композит', 'акп', 'фанер', 'акрил', 'пвх', 'оргстекл',
    'чпу', 'камн', 'столешниц', 'массив', 'столяр', 'менажниц', 'вывеск', 'реклам', 'чат'
]

STOP_WORDS = [
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'швею',
    'ремонт станков', 'купить станок', 'продам станок', 'стрип-пластик',
    'фитнес', 'массаж', 'тренажер', 'тренер', 'цветы', 'букет',
    'торт', 'моти', 'гипс', 'глина',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024'
]

BAD_DOMAINS = [
    'googleadservices', 'yabs.yandex', 'doubleclick.net',
    '2gis.ru', 'yandex.ru/maps', 'uslugi.yandex.ru', 'jsprav.ru',
    'orgpage.ru', 'asktel.ru', 'regtorg.ru', 'zoon.ru', 'yell.ru',
    'youtube.com', 'rutube.ru', 'lemanapro.ru', 'wildberries.ru', 'ozon.ru',
    'instagram.com', 'pikabu.ru', 'nn.ru', 'zao-era.ru'
]

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_to_history(url):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")

def is_url_alive(url):
    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            return resp.status == 200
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

    return has_region and has_topic

def search_orders():
    msk_time = datetime.now(timezone(timedelta(hours=3)))
    print(f"\n[{msk_time.strftime('%H:%M:%S')} МСК] Запуск сканирования...")
    seen_urls = load_history()
    found_count = 0
    checked_count = 0

    for category, queries in SEARCH_GROUPS.items():
        for query in queries:
            results = []
            for b in ['lite', 'html', 'bing']:
                try:
                    with DDGS() as ddgs:
                        results = list(ddgs.text(query, region='ru-ru', max_results=8, backend=b))
                    if results:
                        break
                except Exception:
                    continue

            checked_count += len(results)
            print(f"Запрос '{query}': получено {len(results)} результатов")

            for r in results:
                url = r.get('href', '').strip()
                title = r.get('title', '').strip()
                body = r.get('body', '').strip()
                full_text = f"{title} {body}"

                if url and url not in seen_urls and is_valid_order(url, full_text):
                    if not is_url_alive(url):
                        print(f"Пропуск битой ссылки: {url}")
                        continue

                    seen_urls.add(url)
                    save_to_history(url)
                    found_count += 1
                    tg_msg = (
                        f"🎄 [{category}]\n\n"
                        f"{title}\n\n"
                        f"{body[:240]}...\n\n"
                        f"Открыть: {url}"
                    )
                    send_telegram(tg_msg)
                    time.sleep(1.5)
            time.sleep(2.0)

    summary = f"✅ Радар КРД ({msk_time.strftime('%H:%M')} МСК): проверено {checked_count} ссылок, найдено рабочих: {found_count}."
    print(summary)
    send_telegram(summary)

if __name__ == "__main__":
    search_orders()
