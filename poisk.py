import os
import re
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "Биржи заказов ЧПУ (РФ и КРД)": [
        'site:zakaz-cnc.ru заказ фрезеровка фанера пластик акрил',
        'site:zakaz-cnc.ru заказ раскрой композит АКП 3D фрезеровка',
        'site:mashport.ru/orders фрезерная резка пластик фанера композит',
        'site:mashport.ru/orders раскрой ЧПУ акрил алюминий'
    ],
    "Коммерческие тендеры (КРД и край)": [
        'site:b2b-center.ru Краснодар вывески объемные буквы стенд',
        'site:b2b-center.ru Краснодар фасадные кассеты композит резка',
        'site:zakupki.gov.ru Краснодар изготовление стендов табличек вывесок',
        'site:roseltorg.ru Краснодар вывески оформление декор стенды',
        'site:rts-tender.ru Краснодар вывески оформление декор стенды',
        'site:fabrikant.ru Краснодар резка декор вывески стенды',
        'site:tektorg.ru Краснодар вывески стенды оформление'
    ],
    "Задания на YouDo и биржах (КРД)": [
        'site:youdo.com Краснодар резка фанеры пластика',
        'site:youdo.com Краснодар фрезеровка ЧПУ декор вывеска',
        'site:fl.ru/projects фрезерная резка ЧПУ фанера пластик',
        'site:kwork.ru/projects раскрой ЧПУ фанера пластик 3D'
    ],
    "Живые запросы клиентов в ВК (КРД)": [
        'site:vk.com Краснодар ищу фрезеровка ЧПУ фанера пластик',
        'site:vk.com Краснодар кто вырежет из фанеры акрила пластика',
        'site:vk.com Краснодар ищу подрядчика вывеска объемные буквы',
        'site:vk.com Краснодар фотозона декор заказать изготовить'
    ],
    "Чаты и каналы Telegram (КРД)": [
        'site:t.me Краснодар ищу фрезеровка раскрой ЧПУ',
        'site:t.me Краснодар ищу декор фотозона оформление',
        'site:t.me Краснодар ищу подрядчика вывеска реклама'
    ]
}

REGION_MARKERS = [
    'краснодар', 'крд', 'krd', 'краснодарск', 'динск', 'яблоновск', 'адыге', 'новороссийск', 'сочи', 'анапа'
]

FEDERAL_CNC_PLATFORMS = [
    'zakaz-cnc.ru', 'mashport.ru', 'fl.ru', 'kwork.ru'
]

TOPIC_WORDS = [
    'фанер', 'резк', 'раскро', 'фрезер', 'чпу', 'акрил', 'оргстекл', 'пвх', 'пластик', 'композит', 'акп',
    'декор', 'фотозон', 'вывеск', 'букв', 'табличк', 'стенд', 'упаковк', 'коробк',
    'сувенир', 'подарк', 'оформлен', 'витрин', 'медальниц', 'кассет', '3d', '3д'
]

CLIENT_INTENT_WORDS = [
    'ищу', 'нужен', 'нужна', 'нужны', 'требуется', 'посоветуйте',
    'подскажите', 'кто делает', 'кто может', 'кто вырежет', 'кто занимается',
    'заказать', 'куплю', 'тендер', 'закупка', 'аукцион', 'задание', 'подрядчик', 'чертеж', 'заказ №'
]

TENDER_PLATFORMS = [
    'zakupki.gov.ru', 'roseltorg.ru', 'b2b-center.ru', 'fabrikant.ru',
    'rts-tender.ru', 'sberbank-ast.ru', 'tektorg.ru'
]

STOP_WORDS = [
    'мдф', 'лдсп', 'дсп', 'резка плитки', 'резка керамогранита', 'черный металл', 'чермет', 'сварщик',
    'ремонт станков', 'купить станок', 'продам станок', 'пусконаладка', 'аренда станка',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'требуется швея', 'требуется фрезеровщик',
    'массаж', 'тренер', 'маникюр', 'наращивание', 'торт', 'моти',
    'мцу', 'отключение', 'водоснабжен', 'электроэнерг', 'штормовое', 'дтп', 'пробк',
    'администраци', 'губернатор', 'мэр', 'полици', 'прокуратур', 'суд',
    'собственное производство', 'гарантией', 'доставка и монтаж продукции',
    'подбор инструмента', 'подбор фрезы', 'статья', 'обзор оборудования',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025'
]

BAD_DOMAINS = [
    'avito.ru', 'youla.ru', 'profi.ru', 'uslugi.yandex.ru', 'glavsnab.net',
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

def is_url_alive(url):
    try:
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                'Accept-Language': 'ru-RU,ru;q=0.9'
            }
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            return resp.status in (200, 301, 302)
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

    # Отсекаем пустые главные страницы сайтов без конкретного заказа/тендера
    parsed = urllib.parse.urlparse(url_lower)
    if not parsed.path or parsed.path == '/':
        return False

    # На mashport.ru пропускаем ТОЛЬКО раздел заказов (/orders/), статьи и товары блокируем
    if 'mashport.ru' in url_lower and '/orders/' not in url_lower:
        return False

    # На fl.ru и kwork.ru пропускаем ТОЛЬКО конкретные проекты (/projects/123...)
    if ('fl.ru' in url_lower or 'kwork.ru' in url_lower) and not re.search(r'/projects/\d+', url_lower):
        return False

    # На YouDo пропускаем только конкретные задания (/t123456)
    if 'youdo.com' in url_lower and not re.search(r'youdo\.com/t\d+', url_lower):
        return False

    # Во ВКонтакте пропускаем только посты на стене (wall-) или обсуждения (topic-)
    if 'vk.com' in url_lower and not any(k in url_lower for k in ['wall-', 'wall', 'topic-']):
        return False

    text_lower = text.lower()
    for word in STOP_WORDS:
        if word in text_lower:
            return False

    is_federal_cnc = any(site in url_lower for site in FEDERAL_CNC_PLATFORMS)
    has_region = any(reg in text_lower or reg in url_lower for reg in REGION_MARKERS)

    if not is_federal_cnc and not has_region:
        return False

    has_topic = any(topic in text_lower for topic in TOPIC_WORDS)
    if not has_topic:
        return False

    is_tender = any(site in url_lower for site in TENDER_PLATFORMS)
    is_youdo_task = bool(re.search(r'youdo\.com/t\d+', url_lower))
    has_intent = any(intent in text_lower for intent in CLIENT_INTENT_WORDS)

    return is_tender or is_youdo_task or has_intent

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
                        results = list(ddgs.text(query, region='ru-ru', max_results=10, backend=b))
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
                        f"🎯 [{category}]\n\n"
                        f"{title}\n\n"
                        f"{body[:280]}...\n\n"
                        f"Открыть: {url}"
                    )
                    send_telegram(tg_msg)
                    time.sleep(1.5)
            time.sleep(2.5)

    summary = f"✅ Радар КРД ({msk_time.strftime('%H:%M')} МСК): проверено {checked_count} ссылок, найдено новых: {found_count}."
    print(summary)
    send_telegram(summary)

if __name__ == "__main__":
    search_orders()
