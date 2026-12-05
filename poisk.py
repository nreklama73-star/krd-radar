import os
import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

SEARCH_GROUPS = {
    "Биржа заказов ЧПУ (zakaz-cnc.ru)": [
        'site:zakaz-cnc.ru фрезеровка',
        'site:zakaz-cnc.ru раскрой',
        'site:zakaz-cnc.ru композит OR пластик OR фанера'
    ],
    "Коммерческие тендеры (КРД и край)": [
        'site:b2b-center.ru Краснодар вывеска OR стенд OR композит',
        'site:zakupki.gov.ru Краснодар вывески OR стенды OR таблички',
        'site:roseltorg.ru Краснодар вывески OR декор OR стенды',
        'site:rts-tender.ru Краснодар вывески OR декор OR стенды'
    ],
    "Задания на YouDo (КРД)": [
        'site:youdo.com Краснодар резка',
        'site:youdo.com Краснодар фрезеровка OR вывеска OR декор'
    ],
    "Живые запросы клиентов в ВК (КРД)": [
        'site:vk.com Краснодар ищу фрезеровка OR ЧПУ',
        'site:vk.com Краснодар кто вырежет фанера OR пластик OR акрил',
        'site:vk.com Краснодар ищу вывеска OR фотозона'
    ],
    "Чаты и каналы Telegram (КРД)": [
        'site:t.me Краснодар ищу фрезеровка OR ЧПУ OR раскрой',
        'site:t.me Краснодар ищу вывеска OR декор'
    ]
}

REGION_MARKERS = [
    'краснодар', 'крд', 'krd', 'краснодарск', 'динск', 'яблоновск', 'адыге', 'новороссийск', 'сочи', 'анапа'
]

FEDERAL_CNC_PLATFORMS = [
    'zakaz-cnc.ru', 'fl.ru', 'kwork.ru'
]

TOPIC_WORDS = [
    'фанер', 'резк', 'раскро', 'фрезер', 'чпу', 'акрил', 'оргстекл', 'пвх', 'пластик', 'композит', 'акп',
    'декор', 'фотозон', 'вывеск', 'букв', 'табличк', 'стенд', 'упаковк', 'коробк',
    'сувенир', 'оформлен', 'витрин', 'медальниц', 'кассет', '3d', '3д', 'макет', 'чертеж'
]

CLIENT_INTENT_WORDS = [
    'ищу', 'нужен', 'нужна', 'нужны', 'требуется', 'посоветуйте',
    'подскажите', 'кто делает', 'кто может', 'кто вырежет', 'кто занимается',
    'заказать', 'куплю', 'тендер', 'закупка', 'аукцион', 'задание', 'подрядчик', 'чертеж', 'заказ'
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
    'заказ закрыт', 'находится в архиве', 'снят с публикации', 'прием заявок окончен',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025'
]

BAD_DOMAINS = [
    'avito.ru', 'youla.ru', 'profi.ru', 'uslugi.yandex.ru', 'glavsnab.net', 'mashport.ru',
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
                'задание закрыто', 'задание отменено', 'прием заявок завершен', 'приём заявок окончен'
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

    return is_tender or is_youdo_task or has_intent or ('zakaz-cnc.ru' in url_lower)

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
                tg_msg = "[Свежий заказ FL.ru]\n\n" + title + "\n\n" + desc[:280] + "...\n\nОткрыть: " + link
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
            results = []
            for b in ['lite', 'html', 'bing']:
                try:
                    with DDGS() as ddgs:
                        results = list(ddgs.text(query, region='ru-ru', timelimit='w', max_results=10, backend=b))
                    if results:
                        break
                except Exception:
                    continue

            checked_count += len(results)
            print(f"Запрос '{query}': получено {len(results)} свежих результатов")

            for r in results:
                url = r.get('href', '').strip()
                title = r.get('title', '').strip()
                body = r.get('body', '').strip()
                full_text = f"{title} {body}"

                if url and url not in seen_urls and is_valid_order(url, full_text):
                    if not check_url_open_and_alive(url):
                        print(f"Пропуск закрытого/битого заказа: {url}")
                        seen_urls.add(url)
                        save_to_history(url)
                        continue

                    seen_urls.add(url)
                    save_to_history(url)
                    found_count += 1
                    tg_msg = "[" + category + "]\n\n" + title + "\n\n" + body[:280] + "...\n\nОткрыть: " + url
                    send_telegram(tg_msg)
                    time.sleep(1.5)
            time.sleep(2.5)

    summary = f"Радар КРД ({msk_time.strftime('%H:%M')} МСК): проверено {checked_count} свежих позиций, найдено открытых заказов: {found_count}."
    print(summary)
    send_telegram(summary)

if __name__ == "__main__":
    search_orders()
