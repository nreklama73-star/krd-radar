import os, re, json, time

try:
    from filter_config import HARD_STOP_WORDS, INTENT_MARKERS
except ImportError:
    HARD_STOP_WORDS, INTENT_MARKERS = [], []

HISTORY_FILE = "history.txt"
GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()
MAX_AI_CALLS_PER_RUN = 30

QUICK_STOP = list(set([
    "#реклама", "о рекламодателе", "erid=", "erid:", "ya.cc/t/", "refcode=", "ranvik",
    "ваканси", "резюме", "ищу работу", "разнорабоч", "требуются", "требуется",
    "фасадчики", "фасадчиков", "монтажники", "монтажников", "смена", "зп ", "зарплат",
    "гороскоп", "яндекс ед", "промокод", "толстовк", "куртк", "спортивные штаны",
    "кухонных ножей", "дамасской стали", "фитнес-подписк", "welcome to", "the verge",
    "44-фз", "223-фз", "госзакуп", "дайджест недели", "салат оливье", "глава ",
    " сво ", " всу ", "депутат", "показываем реальный кейс", "кухонный гарнитур",
    "tg_analytics_bot", "парфюм", "косметик", "конфет", "сладкие подарки", "сертификат на",
    "наша первая работа", "как вам?", "оцените работу", "сделали на заказ",
    "вход свободный", "дресс-код", "мастер-класс", "приходите на", "дом книги",
    "подрядчик монтирует", "в 48-ой школе", "в школе", "ремонт отмостки",
    "магнитол", "аудиокассет", "3д принтер", "3d принтер", "светопровод",
    "помогаем студентам", "угасает бизнес", "новости краснодара", "подписку в россии",
    "присадка", "базовой версии", "шкафы-купе", "шкаф-купе", "гардеробы",
    "вашему производству", "реагируем на ваш запрос", "сверх-звуковой", "сверхзвуковой",
    "предлагаем услуги", "оказываем услуги", "принимаем заказы", "выполним раскрой",
    "выполним фрезеровку", "собственное производство", "работаем без посредников",
    "wildberries", "ozon", "артикул вб", "артикул озон", "набор конфет", "букет из",
    "пряничные домики", "наращивание", "брови", "песня на заказ", "конкурс по праздничному"
] + HARD_STOP_WORDS))

GIFT_KEYWORDS = [
    "подарок", "подарк", "сувенир", "гравировк", "именн",
    "шкатулк", "нарды", "ночник", "метрик", "ключниц", "подсвечник", "подарить"
]

TOPIC_HINTS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "фасадн", "вентфасад", "нвф", "полигональн",
    "входную группу", "козырек", "козырёк", "обшивк", "облицовк",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "массив", "столяр", "из дерева", "деревянн", "мдф", "лдсп",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон", "бегущая строка", "неоновая",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "лазерн"
] + GIFT_KEYWORDS

CONVERSATIONAL_SIGNALS = [
    "?", "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "надо", "необходимо",
    "подскажите", "посоветуйте", "кто ", "где ", "почем", "почём", "сколько",
    "срочно", "выручайте", "коллеги", "ребят", "макет", "dxf", "cdr", "лист", "м.п",
    "заказать", "купить", "сделать", "изготовить", "вырезать", "раскроить",
    "фрезернуть", "отфрезеровать", "порезать", "выгравировать", "просчитать", "расчет", "расчёт",
    "подрядчик", "субподряд", "цех", "руководител", "шеф", "начальник", "директор", "мужу", "отцу", "папе", "коллеге"
]

_AI_CACHE, _GENAI_CLIENT, _REJECTED_SAMPLES, _ACTIVE_MODEL = {}, None, [], None
_LAST_AI_CALL_TS, _AI_CALLS_COUNT, _AI_FAIL_STREAK, _AI_DISABLED_FOR_RUN = 0.0, 0, 0, False

def _is_gift_request(text: str) -> bool:
    return any(kw in text.lower() for kw in GIFT_KEYWORDS)

def _get_client_and_model():
    global _GENAI_CLIENT, _ACTIVE_MODEL
    if not GEMINI_API_KEY:
        return None, None
    if _GENAI_CLIENT is None:
        try:
            from google import genai
            _GENAI_CLIENT = genai.Client(api_key=GEMINI_API_KEY)
            available = []
            for m in _GENAI_CLIENT.models.list():
                name = getattr(m, "name", "").replace("models/", "")
                if "gemini" in name and "flash" in name and "image" not in name and "audio" not in name:
                    available.append(name)
            for pref in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite"):
                if pref in available:
                    _ACTIVE_MODEL = pref
                    break
            if not _ACTIVE_MODEL and available:
                _ACTIVE_MODEL = available[0]
            print(f"[ИИ-Анализатор] Выбрана модель: {_ACTIVE_MODEL} (доступны: {available[:5]})")
        except Exception as e:
            print(f"[ИИ-Анализатор] Ошибка инициализации: {e}")
    return _GENAI_CLIENT, _ACTIVE_MODEL

def load_history(filename=HISTORY_FILE):
    if not os.path.exists(filename):
        return set()
    with open(filename, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_history(seen, filename=HISTORY_FILE):
    with open(filename, "w", encoding="utf-8") as f:
        for item in sorted(list(seen))[-3000:]:
            f.write(item + "\n")
    print(f"[ИИ-Анализатор] Запросов к Gemini за запуск: {_AI_CALLS_COUNT}/{MAX_AI_CALLS_PER_RUN}")
    if _REJECTED_SAMPLES:
        print("=== Отсеяно ИИ (примеры) ===")
        for s in _REJECTED_SAMPLES[:8]:
            print(f"  - {s}")

def clean_text(raw):
    t = re.sub(r"<[^>]+>", " ", str(raw))
    t = t.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("'", "'")
    return re.sub(r"\s+", " ", t).strip()

def ask_gemini(text):
    global _LAST_AI_CALL_TS, _AI_CALLS_COUNT, _AI_FAIL_STREAK, _AI_DISABLED_FOR_RUN
    if text in _AI_CACHE:
        return _AI_CACHE[text]
    if _AI_DISABLED_FOR_RUN or _AI_CALLS_COUNT >= MAX_AI_CALLS_PER_RUN:
        return None
    client, model_name = _get_client_and_model()
    if not client or not model_name:
        return None
    elapsed = time.time() - _LAST_AI_CALL_TS
    if elapsed < 4.2:
        time.sleep(4.2 - elapsed)
    prompt = (
        "Ты — менеджер по продажам и фильтр заявок производства «DEKOR-KRD» в Краснодаре.\n"
        "Наши направления:\n"
        "А) B2B и ЧПУ: раскрой и пазовка АКП (композит от 50 руб/м.п.), фрезеровка/резка ПВХ, акрила, оргстекла, фанеры, МДФ и массива, изготовление вывесок, объемных букв, табличек, входных групп и 3D-фасадов.\n"
        "Б) Индивидуальные подарки и сувениры на заказ: изготовление нешаблонных и именных подарков с 3D-фрезеровкой и гравировкой из массива дерева, латуни, дюрали, искусственного камня, акрила (настольные композиции, часы, шкатулки, ночники, нарды, подарки руководителю/мужчине/женщине).\n\n"
        "Проанализируй сообщение из чата. Есть ли в нём живой спрос — автор ищет подрядчика, цех, резку, вывеску, гравировку или спрашивает/выбирает подарок на заказ?\n"
        "ОТКЛОНЯЙ (is_lead: false): прямую рекламу конкурентов/мастеров ('предлагаю услуги', 'делаем на заказ'), посты 'наша работа', статьи, новости, книги, обзоры гаджетов, WB/Ozon, еду, бьюти, афиши, вакансии.\n"
        "Правила ответа (reply): Если ПОДАРОК/ГРАВИРОВКА — НЕ упоминай фанеру, лазер, фасады и АКП! Напиши дружелюбно от DEKOR-KRD (Краснодар) про индивидуальные подарки из массива дерева, латуни, дюрали, искусственного камня и акрила; мягко уточни: 1) кому подарок (пол/возраст), 2) повод, 3) желаемый формат/образ. "
        "Если ФРЕЗЕРОВКА/РАСКРОЙ/ФАСАД/ВЫВЕСКА — деловой ответ про цех в Краснодаре (раскрой АКП от 50 ₽/м, резка пластиков и фанеры, 3D-фасады, вывески без выходных) и просьба прислать макет/размеры.\n"
        "Ответь СТРОГО в JSON без разметки:\n"
        '{"is_lead": true/false, "category": "категория", "reply": "текст ответа 3-4 предложения"}\n\n'
        f"Сообщение:\n{text[:1000]}"
    )
    try:
        _LAST_AI_CALL_TS = time.time()
        _AI_CALLS_COUNT += 1
        resp = client.models.generate_content(model=model_name, contents=prompt)
        ans = (resp.text or "").strip().replace("json", "").strip()
        m = re.search(r"\{.*\}", ans, re.DOTALL)
        parsed = json.loads(m.group(0) if m else ans)
        _AI_CACHE[text] = parsed
        _AI_FAIL_STREAK = 0
        return parsed
    except Exception as e:
        err = str(e)
        print(f"[ИИ-Анализатор] Ошибка ({model_name}): {err[:140]}")
        if "429" in err or "RESOURCE_EXHAUSTED" in err:
            _AI_DISABLED_FOR_RUN = True
        _AI_FAIL_STREAK += 1
        if _AI_FAIL_STREAK >= 3:
            _AI_DISABLED_FOR_RUN = True
        return None

def is_relevant(text: str) -> bool:
    c = clean_text(text)
    t = c.lower()
    if len(t) < 12 or len(t) > 1200 or any(sw in t for sw in QUICK_STOP):
        return False
    has_topic = any(th in t for th in TOPIC_HINTS)
    has_signal = any(s in t for s in CONVERSATIONAL_SIGNALS) or any(m in t for m in INTENT_MARKERS)
    if not (has_topic and has_signal):
        return False
    ai = ask_gemini(c)
    if ai is not None:
        if not ai.get("is_lead", False):
            _REJECTED_SAMPLES.append(c[:140])
            return False
        return True
    return False

def detect_category(text: str) -> str:
    c = clean_text(text)
    ai = ask_gemini(c)
    if ai and ai.get("category"):
        return str(ai["category"]).strip()
    t = c.lower()
    if _is_gift_request(t):
        return "Индивидуальный подарок / гравировка"
    if any(w in t for w in ["композит", "акп", "алюкобонд", "фасад", "вентфасад", "нвф", "пазовк"]):
        return "Раскрой АКП и фасады"
    if any(w in t for w in ["вывеск", "буквы", "лайтбокс", "световой короб", "табличк", "ресепшн"]):
        return "Наружная реклама и вывески"
    return "ЧПУ-фрезеровка и раскрой"

def is_safe_for_auto_reply(text: str) -> bool:
    t = clean_text(text).lower()
    return len(t) >= 12 and not any(sw in t for sw in QUICK_STOP)

def get_clean_pitch(text: str, category: str = None) -> str:
    c = clean_text(text)
    ai = ask_gemini(c)
    if ai and ai.get("reply"):
        return str(ai["reply"]).strip()
    if _is_gift_request(c):
        return "Здравствуйте! Мы в мастерской DEKOR-KRD (Краснодар) создаём индивидуальные, нешаблонные подарки с высокоточной 3D-фрезеровкой и гравировкой из массива дерева, латуни, дюрали, искусственного камня и акрила. Подскажите, пожалуйста, кому подбираете подарок, на какой повод и в каком примерно формате его видите — подберём материалы и предложим конкретные идеи!"
    return "Здравствуйте! Это фрезерный цех DEKOR-KRD (Краснодар). Выполняем точный ЧПУ-раскрой и пазовку АКП (от 50 ₽/м.п.), резку пластиков, акрила и фанеры, а также изготовление 3D-фасадов и вывесок. Работаем без выходных — присылайте макет или размеры, оперативно рассчитаем стоимость и сроки!"
