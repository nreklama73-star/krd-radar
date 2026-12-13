import os
import re
import json
import time

try:
    from filter_config import HARD_STOP_WORDS, INTENT_MARKERS
except ImportError:
    HARD_STOP_WORDS = []
    INTENT_MARKERS = []

HISTORY_FILE = "history.txt"
GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()

QUICK_STOP = list(set([
    "#реклама", "о рекламодателе", "erid=", "erid:", "ya.cc/t/",
    "ваканси", "резюме", "ищу работу", "разнорабоч", "требуются", "требуется",
    "фасадчики", "фасадчиков", "монтажники", "монтажников", "смена", "зп ", "зарплат",
    "гороскоп", "яндекс ед", "промокод", "толстовк", "куртк", "спортивные штаны",
    "кухонных ножей", "дамасской стали", "фитнес-подписк", "welcome to",
    "44-фз", "223-фз", "госзакуп", "дайджест недели",
    " сво ", " всу ", "депутат", "показываем реальный кейс", "кухонный гарнитур",
    "tg_analytics_bot", "парфюм", "косметик", "конфет", "сладкие подарки", "сертификат на",
    "наша первая работа", "как вам?", "оцените работу", "сделали на заказ",
    "вход свободный", "дресс-код", "мастер-класс", "приходите на", "дом книги",
    "подрядчик монтирует", "в 48-ой школе", "в школе", "ремонт отмостки",
    "магнитол", "аудиокассет", "3д принтер", "3d принтер", "светопровод",
    "помогаем студентам", "угасает бизнес", "новости краснодара",
    "присадка", "базовой версии", "шкафы-купе", "шкаф-купе", "гардеробы",
    "вашему производству", "реагируем на ваш запрос", "сверх-звуковой", "сверхзвуковой",
    "предлагаем услуги", "оказываем услуги", "принимаем заказы", "выполним раскрой",
    "выполним фрезеровку", "собственное производство", "работаем без посредников",
    "wildberries", "ozon", "артикул вб", "артикул озон", "набор конфет", "букет из"
] + HARD_STOP_WORDS))

TOPIC_HINTS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "фасадных кассет", "фасадные кассеты", "вентфасад", "нвф", "полигональн",
    "входную группу", "козырек", "козырёк", "обшивк", "облицовк",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "массив", "столяр", "из дерева", "деревянн",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон", "сувенир", "ключниц", "подсвечник",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "гравировк",
    "подарок", "подарк", "подарочн", "именн", "шкатулк", "нарды", "часы настенные", "ночник", "метрик"
]

STRICT_ORDER_SIGNALS = [
    "ищу", "ищем", "нужен подрядчик", "нужен цех", "нужен чпу", "нужен фрезер",
    "нужна фрезеровка", "нужен раскрой", "нужна вывеска", "нужны буквы",
    "нужна гравировка", "нужен подарок", "нужны подарки", "нужен подарочный", "нужен сувенир",
    "хочу купить", "хочу заказать", "где купить", "где заказать",
    "нужно вырезать", "нужно раскроить", "нужно отфрезеровать", "нужно сделать", "нужно изготовить",
    "подскажите где", "подскажите кто", "посоветуйте",
    "кто режет", "кто фрезерует", "кто делает", "кто сделает", "кто гравирует",
    "кто может", "кто занимается", "где раскроить", "где фрезернуть",
    "где вырезать", "где сделать гравировку", "на расчет", "на расчёт",
    "просчитать", "рассчитать стоимость", "заказать", "сколько стоит",
    "порезать", "фрезернуть", "раскроить", "изготовить", "выгравировать",
    "обшить", "облицевать", "подрядчик", "субподряд", "куплю услуги",
    "заказ с биржи", "на заказ"
]

_AI_CACHE = {}
_GENAI_CLIENT = None
_LAST_AI_CALL_TS = 0.0
_AI_FAIL_STREAK = 0
_AI_DISABLED_FOR_RUN = False
_REJECTED_SAMPLES = []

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
        for item in sorted(list(seen))[-3000:]:
            f.write(item + "\n")
    if _REJECTED_SAMPLES:
        print("=== Примеры кандидатов, отсеянных ИИ (для контроля) ===")
        for sample in _REJECTED_SAMPLES[:5]:
            print(f"  - {sample}")

def clean_text(raw):
    text = re.sub(r"<[^>]+>", " ", str(raw))
    text = text.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("'", "'")
    text = re.sub(r"\s+", " ", text).strip()
    return text

def ask_gemini(text):
    global _LAST_AI_CALL_TS, _AI_FAIL_STREAK, _AI_DISABLED_FOR_RUN
    if text in _AI_CACHE:
        return _AI_CACHE[text]

    if _AI_DISABLED_FOR_RUN:
        return None

    client = _get_client()
    if not client:
        return None

    elapsed = time.time() - _LAST_AI_CALL_TS
    if elapsed < 4.5:
        time.sleep(4.5 - elapsed)

    prompt = (
        "Ты — строгий B2B и B2C фильтр заказов для ЧПУ-производства и мастерской «DEKOR-KRD» в Краснодаре.\n"
        "Наши услуги:\n"
        "1. ЧПУ-раскрой и пазовка АКП (композита, от 50 руб/м.п.), резка ПВХ, акрила, полистирола, фанеры и массива.\n"
        "2. Изготовление вывесок, лайтбоксов, табличек, объемных букв, входных групп и 3D-фасадов из АКП.\n"
        "3. Изготовление индивидуальных и оригинальных подарков, подарочных наборов на заказ из дерева, фанеры, акрила (шкатулки, ключницы, ночники, именные подарки на Новый год, сувениры), а также лазерная и фрезерная гравировка на подарках.\n\n"
        "Проанализируй сообщение. Ищет ли автор прямо сейчас исполнителя или магазин, чтобы ЗАКАЗАТЬ или КУПИТЬ за деньги изготовление, резку, гравировку или оригинальный подарок?\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false) в 100% случаев:\n"
        "1. Рекламу конкурентов, мастерских и цехов, которые САМИ предлагают свои услуги или продают свои готовые подарки.\n"
        "2. Посты мастеров, которые хвастаются своей работой ('наша первая работа', 'сделали на заказ', 'оцените').\n"
        "3. Ссылки на маркетплейсы (Wildberries, Ozon), сладкие подарки, цветы, одежду, косметику.\n"
        "4. Городские афиши мероприятий, новости города, вакансии и поиск работы.\n\n"
        "Ответь СТРОГО в формате JSON без markdown:\n"
        '{"is_lead": true/false, "category": "краткая категория", "reply": "живой вежливый ответ клиенту от лица DEKOR-KRD (2-3 предложения, с призывом скинуть идею, макет или размеры)"}\n\n'
        f"Текст сообщения:\n{text[:1000]}"
    )

    last_err = None
    for attempt in range(3):
        try:
            _LAST_AI_CALL_TS = time.time()
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt
            )
            ans = (response.text or "").strip().replace("```json", "").replace("```", "").strip()
            parsed = json.loads(ans)
            _AI_CACHE[text] = parsed
            _AI_FAIL_STREAK = 0
            return parsed
        except Exception as e:
            last_err = e
            if "503" in str(e) or "429" in str(e):
                time.sleep(3.0 * (attempt + 1))
                continue
            break

    _AI_FAIL_STREAK += 1
    print(f"[ИИ-Анализатор] Пропуск ИИ ({_AI_FAIL_STREAK}/3): {last_err}")
    if _AI_FAIL_STREAK >= 3:
        print("[ИИ-Анализатор] Сервер ИИ перегружен — переключаюсь на строгий локальный фильтр до конца цикла.")
        _AI_DISABLED_FOR_RUN = True
    _AI_CACHE[text] = None
    return None

def is_relevant(text):
    t = text.lower()
    if len(t) < 20:
        return False

    if any(stop in t for stop in QUICK_STOP):
        return False

    if not any(hint in t for hint in TOPIC_HINTS):
        return False

    if not any(sig in t for sig in STRICT_ORDER_SIGNALS):
        return False

    ai_res = ask_gemini(text)
    if ai_res is not None:
        is_lead = bool(ai_res.get("is_lead"))
        if not is_lead and len(_REJECTED_SAMPLES) < 5:
            _REJECTED_SAMPLES.append(text[:140])
        return is_lead

    if len(t) > 450:
        return False

    return True

def is_safe_for_auto_reply(text):
    if not is_relevant(text):
        return False
    t = text.lower()
    if len(t) < 25 or len(t) > 550:
        return False
    forbidden = [
        "продам", "продаю", "распродажа", "скидка", "акция", "прайс",
        "наш цех", "свой цех", "#реклама", "erid", "наша первая работа", "вход свободный"
    ]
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
        "Здравствуйте! Увидел ваш запрос. У нас свой ЧПУ-цех и мастерская DEKOR-KRD в Краснодаре: "
        "изготавливаем оригинальные и именные подарки и наборы из дерева, фанеры и акрила с лазерной гравировкой, а также делаем вывески и 3D-фасады. "
        "Напишите, для кого ищете подарок или скиньте идею — предложу варианты и сделаю расчёт!"
    )

def detect_category(text):
    ai_res = ask_gemini(text)
    cat_title = ai_res.get("category") if (ai_res and ai_res.get("category")) else "🎯 Целевой запрос"
    pitch = get_clean_pitch(text)
    return f"🤖 *{cat_title}*\n\n💬 *Ответ менеджера:*\n`{pitch}`"
