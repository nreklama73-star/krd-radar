import time
from analyzer import clean_text, is_relevant, detect_category

WEB_QUERIES = [
    'site:vk.com "Краснодар" "кто делает вывески" OR "посоветуйте рекламное"',
    'site:vk.com "Краснодар" "раскрой фанеры" OR "фрезеровка" ищу OR посоветуйте',
    'site:vk.com "Краснодар" "столешница" "искусственный камень" ищу OR посоветуйте',
    'site:t.me "Краснодар" "раскрой" OR "фрезеровка" OR "композит" ищу OR нужен',
    'site:t.me "Краснодар" "вывеска" OR "объемные буквы" ищу OR нужен',
    'Краснодар форум "где раскроить" OR "где фрезернуть" фанеру OR пластик',
    'Краснодар "вентфасад" OR "фасадные кассеты" ищу подрядчика OR монтажников',
    'Сочи Адлер "фрезеровка" OR "вывеска" ищу подрядчика OR посоветуйте',
    'Новороссийск Анапа "фрезеровка" OR "раскрой" ищу OR заказать'
]

BAD_DOMAINS = [
    "avito.ru", "2gis.ru", "yandex.ru/maps", "uslugi.yandex.ru",
    "zoon.ru", "yell.ru", "profi.ru", "youdo.com", "pulscen.ru", "tiu.ru"
]

def run_web_scout(seen):
    found = []
    total_links_checked = 0

    try:
        from ddgs import DDGS
    except ImportError:
        print("[Разведчик 3 - WEB] Ошибка: не установлена библиотека ddgs (добавьте ddgs в requirements.txt)")
        return []

    with DDGS() as ddgs:
        for query in WEB_QUERIES:
            results = []
            for backend in ["lite", "html", "bing"]:
                try:
                    results = list(ddgs.text(query, region="ru-ru", timelimit="m", max_results=12, backend=backend))
                    if results:
                        break
                except Exception:
                    continue

            total_links_checked += len(results)

            for r in results:
                link = (r.get("href") or "").strip()
                if not link or link in seen:
                    continue

                if any(bad in link.lower() for bad in BAD_DOMAINS):
                    continue

                title = clean_text(r.get("title") or "")
                snippet = clean_text(r.get("body") or "")
                full_text = f"{title}. {snippet}"

                if is_relevant(full_text):
                    seen.add(link)
                    cat = detect_category(full_text)
                    found.append((f"{cat}\n📍 Источник: Интернет / Соцсети ({query[:40]}...)", link, full_text[:500]))

            time.sleep(1.5)

    print(f"[Разведчик 3 - WEB] Запросов: {len(WEB_QUERIES)} | Проверено ссылок: {total_links_checked} | Найдено: {len(found)}")
    return found
