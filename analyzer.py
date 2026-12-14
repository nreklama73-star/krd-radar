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
    "wildberries", "ozon", "артикул вб", "артикул озон", "набор конфет", "букет из",
    "пряничные домики", "наращивание", "брови", "песня на заказ"
] + HARD_STOP_WORDS))

GIFT_KEYWORDS = [
    "подарок", "подарк", "подарочн", "сувенир", "гравировк", "именн",
    "шкатулк", "нарды", "часы настенные", "ночник", "метрик", "ключниц", "подсвечник"
]

TOPIC_HINTS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "фасадных кассет", "фасадные кассеты", "вентфасад", "нвф", "полигональн",
    "входную группу", "козырек", "козырёк", "обшивк", "облицовк",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "массив", "столяр", "из дерева", "деревянн",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон",
    "чпу", "фрезер", "раскро", "пазовк", "развертк"
] + GIFT_KEYWORDS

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


def _is_gift_request(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in GIFT_KEYWORDS)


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
        "Ты — менеджер по продажам мастерской и фрезерного производства «DEKOR-KRD» в Краснодаре.\n"
        "У нас два направления:\n"
        "А) B2B и производство: фрезерный раскрой и пазовка АКП (композита, от 50 руб/м.п.), резка ПВХ, акрила, фанеры и массива, изготовление вывесок, объемных букв, входных групп и 3D-фасадов.\n"
        "Б) Индивидуальные подарки и статусные сувениры: изготовление оригинальных и именных подарков с 3D-фрезеровкой и гравировкой из благородных и современных материалов — массив дерева, латунь, дюраль, искусственный камень, акрил (настольные композиции, дизайнерские часы, шкатулки, ночники, настольные игры, статусные аксессуары).\n\n"
        "Проанализируй сообщение. Ищет ли автор прямо сейчас исполнителя или подарок, чтобы ЗАКАЗАТЬ или КУПИТЬ за деньги?\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false): рекламу конкурентов и мастеров, которые сами продают свои товары/услуги, посты со словами 'наша работа', маркетплейсы (WB/Ozon), еду/пряники, бьюти-услуги, афиши и вакансии.\n\n"
        "ПРАВИЛА СОСТАВЛЕНИЯ ОТВЕТА (поле reply):\n"
        "- Если клиент ищет ПОДАРОК или ГРАВИРОВКУ: НИКОГДА не упоминай фанеру, лазерную гравировку, фасады и АКП! "
        "Напиши живое, дружелюбное сообщение от мастерской DEKOR-KRD (Краснодар). Объясни, что мы создаём индивидуальные, нешаблонные подарки с высокоточной 3D-фрезеровкой и гравировкой из самых разных материалов — от ценного массива дерева и акрила до латуни, дюрали и искусственного камня (настольный декор, дизайнерские часы, шкатулки, игры, статусные аксессуары). "
        "Главная цель — вывести клиента на разговор: мягко уточни то, чего не хватает в его запросе: 1) кому подарок (пол и возраст), 2) на какой повод и 3) в каком примерно формате или образе он его представляет, чтобы исходя из этого мы могли подобрать подходящие материалы и предложить конкретные идеи.\n"
        "- Если клиент ищет ФРЕЗЕРОВКУ, РАСКРОЙ, ФАСАД или ВЫВЕСКУ: напиши четкий деловой ответ про наш фрезерный цех в Краснодаре (раскрой АКП от 50 ₽/м, резка пластиков и фанеры, 3D-фасады, вывески без выходных) и попроси прислать макет или размеры на расчёт.\n\n"
        "Ответь СТРОГО в формате JSON без markdown:\n"
        '{"is_lead": true/false, "category": "краткая категория", "reply": "текст ответа клиенту (3-4 живых предложения)"}\n\n'
        f"Текст сообщения:\n{text[:1000]}"
    )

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
            _AI_FAIL_STREAK += 1
            print(f"[ИИ-Анализатор] Попытка {attempt + 1}/3 не удалась: {e}")
            time.sleep(2.0 * (attempt + 1))

    if _AI_FAIL_STREAK >= 5:
        _AI_DISABLED_FOR_RUN = True
        print("[ИИ-Анализатор] Временно отключён на текущий запуск из-за серии ошибок API.")
    return None


def _passes_local_prefilter(text: str) -> bool:
    t = text.lower().strip()
    if len(t) < 12:
        return False
    if any(sw in t for sw in QUICK_STOP):
        return False
    has_topic = any(th in t for th in TOPIC_HINTS)
    has_signal = any(sig in t for sig in STRICT_ORDER_SIGNALS) or any(m in t for m in INTENT_MARKERS)
    return has_topic and has_signal


def is_relevant(text: str) -> bool:
    cleaned = clean_text(text)
    if not _passes_local_prefilter(cleaned):
        return False

    ai_res = ask_gemini(cleaned)
    if ai_res is not None:
        is_lead = bool(ai_res.get("is_lead", False))
        if not is_lead:
            _REJECTED_SAMPLES.append(cleaned[:140])
        return is_lead

    return True


def detect_category(text: str) -> str:
    cleaned = clean_text(text)
    ai_res = ask_gemini(cleaned)
    if ai_res and ai_res.get("category"):
        return str(ai_res["category"]).strip()

    t = cleaned.lower()
    if _is_gift_request(t):
        return "Индивидуальный подарок / гравировка"
    if any(w in t for w in ["композит", "акп", "алюкобонд", "фасад", "вентфасад", "нвф", "пазовк"]):
        return "Раскрой АКП и фасады"
    if any(w in t for w in ["вывеск", "буквы", "лайтбокс", "световой короб", "табличк", "ресепшн"]):
        return "Наружная реклама и вывески"
    return "ЧПУ-фрезеровка и раскрой"


def is_safe_for_auto_reply(text: str) -> bool:
    t = clean_text(text).lower()
