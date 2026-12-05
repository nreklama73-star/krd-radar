import os
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from ddgs import DDGS

TG_BOT_TOKEN = "9133427284:AAEn5foN-8rM2Hl4V1Bd7exKpBm8Qb_8wuM"
TG_CHAT_ID = "1077059512"
HISTORY_FILE = "history.txt"

# Целевые запросы по конкретным площадкам с заказами и живыми обсуждениями
SEARCH_GROUPS = {
    "Горячие заказы: Авито и Юла (КРД)": [
        'site:avito.ru/krasnodar "ищу" резка фанеры OR лазерная резка',
        'site:avito.ru/krasnodar "требуется" декор OR фотозона OR вывеска',
        'site:avito.ru/krasnodar "заказать" корпоративные подарки OR коробка из фанеры',
        'site:youla.ru/krasnodar "ищу" OR "нужен" декор OR резка'
    ],
    "Запросы в соцсетях: ВКонтакте (КРД)": [
        'site:vk.com "Краснодар" "ищу" кто вырежет OR лазерная резка',
        'site:vk.com "Краснодар" "посоветуйте" фотозону OR новогодний декор',
        'site:vk.com "Краснодар" "ищу подрядчика" декор OR оформление',
        'site:vk.com "Краснодар" корпоративные подарки новый год заказать'
    ],
    "Биржи и тендеры (КРД)": [
        'site:profi.ru "Краснодар" лазерная резка OR фрезерная резка',
        'site:profi.ru "Краснодар" изготовление декора OR фотозоны',
        'site:youdo.com "Краснодар" резка фанеры OR изготовить декор',
        'site:zakupki.gov.ru "Краснодар" новогоднее оформление OR фотозона'
    ],
    "Живые чаты и каналы Telegram (КРД)": [
        'site:t.me "Краснодар" "ищу" резка OR декор OR сувениры',
        'site:t.me "Краснодар" чат декораторов OR ивент',
        'site:t.me "Краснодар" объявления услуги чат',
        'site:t.me "Краснодар" ЖК чат соседей'
    ]
}

REGION_MARKERS = [
    'краснодар', 'крд', 'krd', 'краснодарск', 'юфо', 'динск', 'яблоновск', 'адыге'
]

# Убрали "лазерная/фрезерная резка", чтобы не отсекать заказы клиентов!
# Оставили только явный мусор: продажу станков, вакансии и прошлые годы.
STOP_WORDS = [
    'ремонт станков', 'купить станок', 'продам станок', 'пусконаладка',
    'вакансия', 'требуется оператор', 'ищу работу', 'резюме', 'требуется швея',
    'массаж', 'тренер', 'маникюр', 'наращивание', 'торт', 'моти',
    '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025'
]

# Маркеры того, что это именно заказчик, а не реклама конкурента
CLIENT_INTENT_WORDS = [
    'ищу', 'нужен', 'нужна', 'нужны', 'требуется', 'посоветуйте',
    'подскажите', 'кто делает', 'кто может', 'кто вырежет', 'заказать',
    'куплю', 'тендер', 'закупка', 'чат', 'группа', 'обсуждение'
]

BAD_DOMAINS = [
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
        # Авито, ВК и Профи.ру часто отдают 403/429 ботам, но сама ссылка рабочая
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
    url_lower = url.lower()
    for bad in BAD_DOMAINS:
        if bad in url_lower:
            return False

    text_lower = text.lower()
    for word in STOP_WORDS:
        if word in text_lower:
            return False

    has_region = any(reg in text_lower or reg in url_lower for reg in REGION_MARKERS)
    if not has_region:
        return False

    # Проверяем, что в тексте есть намерение заказчика или это ссылка на чат/тендер
    is_special_source = any(src in url_lower for src in ['t.me/', 'zakupki.gov.ru', 'profi.ru', 'youdo.com'])
    has_intent = any(intent in text_lower for intent in CLIENT_INTENT_WORDS)

    return is_special_source or has_intent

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
                    # timelimit='m' ограничивает поиск последним месяцем, чтобы не тащить старьё
                    with DDGS() as ddgs:
                        results = list(ddgs.text(query, region='ru-ru', timelimit='m', max_results=10, backend=b))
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
                        f"{body[:260]}...\n\n"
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
