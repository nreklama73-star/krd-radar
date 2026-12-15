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
    "пряничные домики", "наращивание", "брови", "песня на заказ", "конкурс по праздничному",
    "продаю", "продам", "зажигалку", "покрасить", "разгрузить", "грузчик", "сдам ", "сниму "
] + HARD_STOP_WORDS))

GIFT_KEYWORDS = [
    "гравировк", "шкатулк", "нарды", "ночник", "метрик", "ключниц", "подсвечник",
    "подарок руководителю", "подарок шефу", "подарок директору", "именной подарок",
    "оригинальный подарок", "подарок на заказ", "сувенир на заказ"
]

TOPIC_HINTS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "фасадн", "вентфасад", "нвф", "полигональн",
    "входную группу", "козырек", "козырёк", "обшивк", "облицовк",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "мдф", "лдсп", "латун", "дюрал",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон", "бегущая строка", "неоновая",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "лазерн"
] + GIFT_KEYWORDS

CONVERSATIONAL_SIGNALS = [
    "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "необходимо",
    "подскажите", "посоветуйте", "кто режет", "кто делает", "кто занимается",
    "где заказать", "где вырезать", "где раскроить", "почем", "почём",
    "срочно", "выручайте", "макет", "dxf", "cdr", "dwg", "м.п",
    "заказать", "изготовить", "вырезать", "раскроить",
    "фрезернуть", "отфрезеровать", "порезать", "выгравировать", "просчитать", "расчет", "расчёт",
    "подрядчик", "субподряд", "цех"
] + INTENT_MARKERS

_AI_CACHE, _GENAI_CLIENT, _REJECTED_SAMPLES, _ACTIVE_MODEL = {}, None, [], None
_LAST_AI_CALL_TS, _AI_CALLS_COUNT, _AI_FAIL_STREAK, _AI_DISABLED_FOR_RUN = 0.0, 0, 0, False
_SUMMARY_PRINTED = False

def _is_gift_request(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in GIFT_KEYWORDS)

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
            for pref in ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.0-flash"):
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
    global _SUMMARY_PRINTED
    with open(filename, "w", encoding="utf-8") as f:
        for item in sorted(list(seen))[-3000:]:
            f.write(item + "\n")
    if not _SUMMARY_PRINTED:
        _SUMMARY_PRINTED = True
        print(f"[ИИ-Анализатор] Запросов к Gemini за запуск: {_AI_CALLS_COUNT}/{MAX_AI_CALLS_PER_RUN}")
        if _REJECTED_SAMPLES:
            print("=== Отсеяно ИИ (примеры) ===")
            for s in _REJECTED_SAMPLES[:8]:
                print(f"  - {s}")

def clean_text(raw):
    t = re.sub(r"<[^>]+>", " ", str(raw))
    t = t.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'")
    return re.sub(r"\s+", " ", t).strip()

def _passes_prefilter(text: str) -> bool:
    t = text.lower()
    if len(t) < 15 or len(t) > 2500:
        return False
    if any(sw in t for sw in QUICK_STOP):
        return False
    has_topic = any(th in t for th in TOPIC_HINTS)
    if not has_topic:
        return False
    has_intent = any(sig in t for sig in CONVERSATIONAL_SIGNALS)
    return has_intent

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
        "ОТКЛОНЯЙ (is_lead: false): прямую рекламу конкурентов/мастеров ('предлагаю услуги', 'делаем на заказ'), посты 'наша работа', статьи, новости, книги, обзоры гаджетов, WB/Ozon, еду, бьюти, афиши, вакансии, продажу б/у вещей.\n"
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
        ans = (resp.text or "").strip().replace("```json", "").replace("```", "").strip()
        m = re.search(r"\{.*\}", ans, re.DOTALL)
        parsed = json.loads(m.group(0) if m else ans)
        _AI_CACHE[text] = parsed
        _AI_FAIL_STREAK = 0
        return parsed
    except Exception as e:
        _AI_FAIL_STREAK += 1
        print(f"[ИИ-Анализатор] Ошибка вызова Gemini ({_AI_FAIL_STREAK}): {e}")
        if _AI_FAIL_STREAK >= 4:
            _AI_DISABLED_FOR_RUN = True
        return None

def is_relevant(text: str) -> bool:
    if not _passes_prefilter(text):
        return False
    ai_res = ask_gemini(text)
    if ai_res is not None:
        if ai_res.get("is_lead") is True:
            return True
        _REJECTED_SAMPLES.append(text[:110])
        return False
    # Резервный строгий фильтр, если лимит Gemini исчерпан или API недоступно
    t = text.lower()
    strong_topics = ("чпу", "фрезер", "раскро", "композит", "акп", "пазовк", "вентфасад", "3d-фасад", "объемные буквы", "объёмные буквы", "световой короб")
    strong_intents = ("ищу", "нужен", "нужна", "нужно", "кто режет", "кто делает", "заказать", "просчитать", "расчет", "расчёт")
    return any(st in t for st in strong_topics) and any(si in t for si in strong_intents)

def detect_category(text: str) -> str:
    ai_res = _AI_CACHE.get(text)
    if ai_res and ai_res.get("category"):
        return f"🎯 {ai_res['category']}"
    if _is_gift_request(text):
        return "🎁 Подарки и гравировка (фильтр)"
    return "⚙️ ЧПУ-раскрой / Фасады / Реклама (фильтр)"

def is_safe_for_auto_reply(text: str) -> bool:
    ai_res = _AI_CACHE.get(text)
    if not ai_res or ai_res.get("is_lead") is not True:
        return False
    reply = (ai_res.get("reply") or "").strip()
    return len(reply) >= 35

def get_clean_pitch(text: str) -> str:
    ai_res = _AI_CACHE.get(text)
    if ai_res and ai_res.get("reply"):
        return ai_res["reply"].strip()
    if _is_gift_request(text):
        return (
            "Здравствуйте! Мы в DEKOR-KRD (Краснодар) делаем индивидуальные подарки на заказ с 3D-фрезеровкой и гравировкой "
            "из массива дерева, латуни, дюрали, искусственного камня и акрила. Подскажите, пожалуйста: 1) кому выбираете подарок, "
            "2) какой повод и 3) есть ли пожелания по формату или бюджету?"
        )
    return (
        "Здравствуйте! Цех DEKOR-KRD в Краснодаре: выполняем ЧПУ-раскрой и пазовку АКП (от 50 ₽/м.п.), "
        "резку ПВХ, акрила и фанеры на поле 2000×4000 мм, изготавливаем 3D-фасады и вывески без выходных. "
        "Пришлите размеры или макет — быстро сделаем расчёт!"
    )
