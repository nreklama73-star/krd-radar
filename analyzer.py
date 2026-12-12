import os
import re
import json
import time

HISTORY_FILE = "history.txt"
GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()

# Отсекаем только 100% мусор: новости, политику, вакансии, рекламу с erid и бытовые товары
QUICK_STOP = [
    "#реклама", "о рекламодателе", "erid=", "erid:", "ya.cc/t/",
    "ваканси", "резюме", "ищу работу", "разнорабоч", "зп ", "зарплат", "оклад",
    "гороскоп", "яндекс ед", "промокод", "толстовк", "куртк", "спортивные штаны",
    "кухонных ножей", "дамасской стали", "фитнес-подписк", "welcome to",
    "памятник", "44-фз", "223-фз", "госзакуп", "дайджест недели",
    "сво", "всу", "депутат", "урок доброты", "школьник", "восьмиклассник",
    "заповедник", "царской охоты", "гранты по", "кухонный гарнитур", "кухня на заказ"
]

# Профильные слова (материалы, станок, изделия)
TOPIC_HINTS = [
    "композит", "алюмокомпозит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "кассет", "вентфасад", "нвф", "полигональн", "входную группу", "входная группа",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "искусственный камень", "акриловый камень",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "лазерн", "корел", "cdr", "dxf"
]

# Маркеры чужой саморекламы (когда цех или салон рекламирует сам себя)
SELF_PROMO_MARKERS = [
    "наш цех", "нашего производства", "собственное производство", "услуги фрезеровки",
    "оказываем услуги", "принимаем заказы на", "делимся результатом", "нашей работы",
    "выбрали матовые фасады", "показываем реальный кейс", "скидки на весь ассортимент",
    "прайс-лист на наши", "звоните прямо сейчас", "наш адрес:", "ждем вас по адресу"
]

_AI_CACHE = {}
_GENAI_CLIENT = None

def _get_client():
    global _GENAI_CLIENT
    if _GENAI_CLIENT is None and GEMINI_API_KEY:
        try:
            from google import genai
            _GENAI_CLIENT = genai.Client(api_key=GEMINI_API_KEY)
        except Exception as e:
            print(f"[ИИ-Анализатор] Ошибка инициализации SDK: {e}")
    return _GENAI_CLIENT

def load_history(filename=HISTORY_FILE):
    if not os.path.exists(filename):
        return set()
    with open(filename, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_history(seen, filename=HISTORY_FILE):
    with open(filename, "w", encoding="utf-8") as f:
        for item in sorted(list(seen))[-4000:]:
            f.write(item + "\n")

def clean_text(raw):
    text = re.sub(r"<[^>]+>", " ", str(raw))
    text = text.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#039;", "'")
    text = re.sub(r"\s+", " ", text).strip()
    return text

def ask_gemini(text):
    if text in _AI_CACHE:
        return _AI_CACHE[text]

    client = _get_client()
    if not client:
        return None

    prompt = (
        "Ты — менеджер по продажам ЧПУ-производства «DEKOR-KRD» в Краснодаре.\n"
        "Наши услуги: ЧПУ-раскрой и фрезеровка листов АКП (композита), ПВХ, акрила, фанеры, изготовление вывесок и объемных букв, "
        "проектирование и сборка фасадных 3D-кассет из АКП (в т.ч. удаленно по РФ), изделия из искусственного акрилового камня.\n\n"
        "ЗАДАЧА: Определи, может ли автор этого сообщения быть ЗАКАЗЧИКОМ или ПАРТНЕРОМ (дизайнером, рекламщиком, прорабом, снабженцем), "
        "которому нужно что-то вырезать, отфрезеровать, сделать вывеску, кассеты или развертку.\n"
        "ОТКЛОНЯЙ (is_lead: false): новости, политику, вакансии, продажу бытовых товаров, рекламу кухонь/шкафов и хвастовство чужих цехов.\n\n"
        "Ответь СТРОГО в формате JSON без markdown:\n"
        '{"is_lead": true/false, "category": "краткая суть", "reply": "живой вежливый ответ от DEKOR-KRD (2 предложения, с просьбой прислать макет или размеры)"}\n\n'
        f"Текст:\n{text[:1000]}"
    )

    models_to_try = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]

    for model_name in models_to_try:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )
                ans = (response.text or "").strip().replace("```json", "").replace("```", "").strip()
                parsed = json.loads(ans)
                _AI_CACHE[text] = parsed
                return parsed
            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "429" in err_str or "UNAVAILABLE" in err_str:
                    time.sleep(3)
                    continue
                print(f"[ИИ-Анализатор] Ошибка ({model_name}): {e}")
                break

    _AI_CACHE[text] = None
    return None

def is_relevant(text):
    t = text.lower()
    if len(t) < 12:
        return False
    if any(stop in t for stop in QUICK_STOP):
        return False
    if not any(hint in t for hint in TOPIC_HINTS):
        return False
    if any(sp in t for sp in SELF_PROMO_MARKERS):
        return False

    # Если работает ИИ — доверяем его оценке смысла (без жестких рамок на глаголы)
    ai_res = ask_gemini(text)
    if ai_res is not None:
        return bool(ai_res.get("is_lead"))

    # СБАЛАНСИРОВАННЫЙ РЕЗЕРВНЫЙ ФИЛЬТР (если ИИ недоступен):
    # 1. Отсекаем длинные статьи/новости (> 600 символов)
    if len(t) > 600:
        return False

    # 2. Мягкие признаки живого заказа: вопрос, размеры/толщина, формат файла, цена/сроки или просьба
    soft_signals = [
        "?", "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "требуется", "необходим",
        "подскаж", "посоветуй", "кто ", "где ", "на расчет", "на расчёт", "просчет", "просчёт",
        "заказать", "сколько", "цена", "стоимость", "срочно", "сегодня", "завтра",
        "порезать", "фрезернуть", "раскроить", "сделать", "изготовить", "вырезать",
        "подрядчик", "макет", "чертеж", "чертёж", "развертк", "размер", "мм", "листов", "листа",
        "корел", "cdr", "dxf", "dwg", "краснодар", "сочи", "новороссийск", "анапа"
    ]
    return any(s in t for s in soft_signals)

def is_safe_for_auto_reply(text):
    if not is_relevant(text):
        return False
    t = text.lower()
    if len(t) > 550:
        return False
    forbidden = ["продам", "продаю", "распродажа", "скидка", "акция", "прайс", "#реклама", "erid"]
    if any(b in t for b in forbidden):
        return False
    ai_res = ask_gemini(text)
    if ai_res is not None:
        return bool(ai_res.get("is_lead"))
    return True

def get_clean_pitch(text):
    ai_res = ask_gemini(text)
    if ai_res and ai_res.get("reply"):
        return ai_res["reply"].strip()
    return (
        "Здравствуйте! Увидел ваш запрос. У нас свой ЧПУ-цех DEKOR-KRD в Краснодаре (стол 2000×4000 мм): "
        "режем и фрезеруем АКП (от 50 ₽/м), ПВХ, акрил, фанеру, делаем кассеты и вывески, работаем без выходных. "
        "Пришлите макет или размеры — оперативно сделаю расчет!"
    )

def detect_category(text):
    ai_res = ask_gemini(text)
    cat_title = ai_res.get("category") if (ai_res and ai_res.get("category")) else "🎯 Целевой запрос"
    pitch = get_clean_pitch(text)
    return f"🤖 *{cat_title}*\n\n💬 *Ответ менеджера:*\n`{pitch}`"
