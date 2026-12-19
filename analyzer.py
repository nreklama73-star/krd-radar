import os
import re
import json
import time
import hashlib

try:
    from filter_config import HARD_STOP_WORDS, INTENT_MARKERS
except ImportError:
    HARD_STOP_WORDS, INTENT_MARKERS = [], []

HISTORY_FILE = "history.txt"
GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()
MAX_AI_CALLS_PER_RUN = 25

FOREIGN_CITIES = [
    "москва", "москве", "московск", "мск", "спб", "питер", "санкт-петербург",
    "красноярск", "новосибирск", "екатеринбург", "казань", "нижний новгород",
    "челябинск", "самара", "омск", "уфа", "пермь", "воронеж", "волгоград",
    "липецк", "тюмень", "иркутск", "хабаровск", "владивосток", "калининград",
    "белград", "балашиха", "истра"
]

QUICK_STOP = list(set([
    "#реклама", "о рекламодателе", "erid=", "erid:", "ya.cc/t/", "refcode=", "ranvik",
    "ваканси", "резюме", "ищу работу", "разнорабоч", "требуются", "требуется",
    "грузчик", "подсобник", "оператор чпу", "оператора чпу", "фрезеровщика",
    "сборщик", "монтажник", "упаковщик", "график работы", "оплата ежедневн",
    "смена", "зп ", "зарплат", "оклад", "вахта", "трудоустройств",
    "гороскоп", "яндекс ед", "промокод", "толстовк",
    "куртк", "спортивные штаны", "кухонных ножей", "дамасской стали", "фитнес-подписк",
    "44-фз", "223-фз", "госзакуп", "дайджест недели", "салат оливье", "глава ",
    " сво ", " всу ", "депутат", "tg_analytics_bot", "парфюм", "косметик", "конфет",
    "сладкие подарки", "сертификат на", "вход свободный", "дресс-код", "мастер-класс",
    "помогаем студентам", "новости краснодара", "wildberries", "ozon", "артикул вб",
    "артикул озон", "букет из", "наращивание", "брови", "песня на заказ",
    "продаю", "продам", "зажигалку", "покрасить", "разгрузить", "сдам ", "сниму ",
    "наше производство", "собственное производство", "услуги фрезеровки", "выполним раскрой",
    "фасады мдф", "мебельные фасады", "эмаль", "пленка пвх", "плёнка пвх", "раскрой лдсп"
] + HARD_STOP_WORDS))

HORECA_KEYWORDS = [
    "стейк-доск", "доски для стейк", "доски для подач", "доска для подач",
    "шашлычн", "блюдо для шашлык", "поднос из дерев", "деревянный поднос",
    "деревянные поднос", "менажниц", "пашотниц", "платтер", "посуда из дерев",
    "деревянная посуд", "деревянную посуд", "посуда из ясен", "доски из ясен",
    "доски из дуб", "разделочные доски опт", "доски с логотип", "гравировка на доск",
    "для ресторана", "для кафе", "для гриль", "для бургерн", "horeca", "хорека"
]

FACADE_KEYWORDS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "фасад", "вентфасад", "нвф", "полигональн", "кассет",
    "входную группу", "входная группа", "козырек", "козырёк", "обшивк", "облицовк", "забор", "ворот"
]

CNC_KEYWORDS = FACADE_KEYWORDS + [
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "мдф", "массив", "латун", "дюрал",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон", "перегородк", "зеркал",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "лазерн", "гравировк"
]

TOPIC_HINTS = CNC_KEYWORDS + HORECA_KEYWORDS

CONVERSATIONAL_SIGNALS = [
    "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "необходимо",
    "подскажите", "посоветуйте", "кто режет", "кто делает", "кто занимается", "кто возьмет",
    "где заказать", "где вырезать", "где раскроить", "почем", "почём", "сколько стоит", "цена", "прайс",
    "срочно", "выручайте", "макет", "dxf", "cdr", "dwg", "м.п", "кв.м", "м2", "квадрат",
    "заказать", "изготовить", "вырезать", "раскроить", "фрезернуть",
    "отфрезеровать", "порезать", "выгравировать", "просчитать",
    "расчет", "расчёт", "подрядчик", "субподряд", "бригад", "партию", "оптом", "тираж"
]

_AI_CACHE, _GENAI_CLIENT, _REJECTED_SAMPLES, _MODEL_CHAIN = {}, None, [], []
_LAST_AI_CALL_TS, _AI_CALLS_COUNT, _AI_FAIL_STREAK, _AI_DISABLED_FOR_RUN = 0.0, 0, 0, False
_SUMMARY_PRINTED = False


def get_text_fingerprint(text: str) -> str:
    cleaned = re.sub(r"\[Источник:[^\]]+\]", "", text)
    cleaned = re.sub(r"https?://\S+|@\w+", "", cleaned.lower())
    cleaned = re.sub(r"[^a-zа-яё0-9]", "", cleaned)
    if len(cleaned) < 20:
        return ""
    digest = hashlib.md5(cleaned[:300].encode("utf-8")).hexdigest()[:16]
    return f"txt_hash_{digest}"


def _is_horeca_request(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in HORECA_KEYWORDS)


def _is_facade_request(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in FACADE_KEYWORDS)


def select_portfolio_photos(text: str) -> list:
    """Подбирает релевантные фото из папки portfolio/ под тему запроса."""
    t = text.lower()
    candidates = []
    if _is_horeca_request(t):
        candidates = ["portfolio/horeca_wood.jpg", "portfolio/horeca_steak.jpg"]
    elif _is_facade_request(t):
        candidates = ["portfolio/facade_3d.jpg", "portfolio/gates_led.jpg", "portfolio/cnc_cut.jpg"]
    elif any(k in t for k in ["камень", "подоконник", "перегородк", "зеркал", "интерьер", "светильник"]):
        candidates = ["portfolio/interior_stone.jpg", "portfolio/facade_3d.jpg"]
    else:
        candidates = ["portfolio/cnc_cut.jpg", "portfolio/facade_3d.jpg"]

    return [p for p in candidates if os.path.exists(p) and os.path.getsize(p) > 1024][:3]


def _get_client_and_models():
    global _GENAI_CLIENT, _MODEL_CHAIN
    if not GEMINI_API_KEY:
        return None, []
    if _GENAI_CLIENT is None:
        try:
            from google import genai
            _GENAI_CLIENT = genai.Client(api_key=GEMINI_API_KEY)
            available = []
            for m in _GENAI_CLIENT.models.list():
                name = getattr(m, "name", "").replace("models/", "")
                if "gemini" in name and "flash" in name and "image" not in name and "audio" not in name:
                    if not name.startswith("gemini-2.5"):
                        available.append(name)

            preferred = (
                "gemini-3.5-flash-lite",
                "gemini-3.5-flash",
                "gemini-3.1-flash-lite",
                "gemini-3-flash-preview",
            )
            chain = [p for p in preferred if p in available]
            for a in available:
                if a not in chain:
                    chain.append(a)
            if not chain:
                chain = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]

            _MODEL_CHAIN = chain[:4]
            print(f"[ИИ-Анализатор] Цепочка моделей: {' -> '.join(_MODEL_CHAIN)} | Лимит вызовов: {MAX_AI_CALLS_PER_RUN}")
        except Exception as e:
            print(f"[ИИ-Анализатор] Ошибка инициализации: {e}")
    return _GENAI_CLIENT, _MODEL_CHAIN


def load_history(filename=HISTORY_FILE):
    if not os.path.exists(filename):
        return set()
    with open(filename, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def save_history(seen, filename=HISTORY_FILE):
    global _SUMMARY_PRINTED
    with open(filename, "w", encoding="utf-8") as f:
        for item in sorted(list(seen))[-6000:]:
            f.write(item + "\n")
    if not _SUMMARY_PRINTED:
        _SUMMARY_PRINTED = True
        print(f"[ИИ-Анализатор] Использовано токенов-запросов: {_AI_CALLS_COUNT}/{MAX_AI_CALLS_PER_RUN}")
        if _REJECTED_SAMPLES:
            print("=== Отсеяно ИИ (примеры) ===")
            for s in _REJECTED_SAMPLES[:5]:
                print(f"  - {s}")


def clean_text(raw):
    t = re.sub(r"<[^>]+>", " ", str(raw))
    t = t.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", t).strip()


def _passes_prefilter(text: str) -> bool:
    t = text.lower()
    if len(t) < 18 or len(t) > 2200:
        return False
    if any(sw in t for sw in QUICK_STOP):
        return False
    if not _is_horeca_request(t):
        if any(fc in t for fc in FOREIGN_CITIES):
            return False
    if not any(th in t for th in TOPIC_HINTS):
        return False
    return any(sig in t for sig in CONVERSATIONAL_SIGNALS)


def ask_gemini(text):
    global _LAST_AI_CALL_TS, _AI_CALLS_COUNT, _AI_FAIL_STREAK, _AI_DISABLED_FOR_RUN
    if text in _AI_CACHE:
        return _AI_CACHE[text]
    if _AI_DISABLED_FOR_RUN or _AI_CALLS_COUNT >= MAX_AI_CALLS_PER_RUN:
        return None
    client, models = _get_client_and_models()
    if not client or not models:
        return None

    elapsed = time.time() - _LAST_AI_CALL_TS
    if elapsed < 2.5:
        time.sleep(2.5 - elapsed)

    prompt = (
        "Ты — коммерческий директор производственного бюро «DEKOR-23» в Краснодаре (ул. им. Котлярова Н.С., 6).\n"
        "Наши ключевые направления:\n"
        "1) Архитектурные 3D-фасады из АКП (полигональные, параметрические кассеты, входные группы, козырьки, заборы и ворота с LED-подсветкой) — проектирование развёрток, раскрой и сборка под ключ от 12 000 ₽/м².\n"
        "2) Промышленный ЧПУ-раскрой и V-пазовка АКП (45–50 ₽/м.п.), резка ПВХ (от 40 ₽/м.п.), акрила, фанеры, латуни и композита на крупноформатном столе 2000×4000 мм.\n"
        "3) Термовакуумная формовка и обработка акрилового искусственного камня (подоконники, столешницы, светильники, стеновые панели).\n"
        "4) Сервировочная посуда из массива ясеня для ресторанов и HoReCa (стейк-доски, шашлычные подносы, менажницы с гравировкой логотипа, от 3 400 до 6 800 ₽, оптовые скидки от 10 и 30 шт.).\n\n"
        "Оцени сообщение. ОДОБРЯЙ (is_lead: true) ТОЛЬКО если автор ИЩЕТ исполнителя/производство в Краснодаре/ЮФО (или опт по HoReCa), чтобы ЗАКАЗАТЬ раскрой, 3D-фасад, кассеты, ворота/забор с подсветкой, ЧПУ-резку, обработку акрилового камня или партию деревянной посуды.\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false): чужие города (Москва, СПб, Красноярск и др. по услугам резки), мебельные фасады из МДФ/эмали/плёнки, рекламу цехов, вакансии, новости.\n"
        "Сформируй СОЛИДНОЕ, РАЗВЁРНУТОЕ коммерческое предложение (4–5 предложений, без упоминания личных имён, от лица производственного цеха DEKOR-23, Краснодар) с конкретными преимуществами, цифрами, упоминанием приложенных образцов работ и контактами для связи (+7 927 117-92-01, +7 937 225-74-78).\n"
        "Ответ СТРОГО JSON:\n"
        '{"is_lead": true/false, "category": "Заказ: 3D-фасады и АКП / Заказ: ЧПУ и Акрил / Заказ: Посуда HoReCa", "reply": "текст солидного КП"}\n\n'
        f"Текст:\n{text[:800]}"
    )

    _LAST_AI_CALL_TS = time.time()
    _AI_CALLS_COUNT += 1

    last_err = None
    for model_name in models:
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt)
            ans = (resp.text or "").strip().replace("```json", "").replace("```", "").strip()
            m = re.search(r"\{.*\}", ans, re.DOTALL)
            parsed = json.loads(m.group(0) if m else ans)
            _AI_CACHE[text] = parsed
            _AI_FAIL_STREAK = 0
            return parsed
        except Exception as e:
            last_err = e
            err_str = str(e)
            if "404" in err_str or "NOT_FOUND" in err_str:
                continue
            if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                time.sleep(1.5)
                continue
            break

    _AI_FAIL_STREAK += 1
    print(f"[ИИ-Анализатор] Ошибка Gemini ({_AI_FAIL_STREAK}): {last_err}")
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
        _REJECTED_SAMPLES.append(text[:100])
        return False
    return False


is_relevant_lead = is_relevant


def detect_category(text: str) -> str:
    ai_res = _AI_CACHE.get(text)
    if ai_res and ai_res.get("category"):
        return f"🔥 {ai_res['category']}"
    if _is_horeca_request(text):
        return "🍽 Запрос: Посуда из дерева / HoReCa"
    if _is_facade_request(text):
        return "🏛 Запрос: 3D-фасады / Кассеты АКП"
    return "⚡ Запрос: ЧПУ-раскрой / Акриловый камень"


def is_safe_for_auto_reply(text: str) -> bool:
    ai_res = _AI_CACHE.get(text)
    if not ai_res or ai_res.get("is_lead") is not True:
        return False
    reply = (ai_res.get("reply") or "").strip()
    return len(reply) >= 40


def get_clean_pitch(text: str) -> str:
    ai_res = _AI_CACHE.get(text)
    if ai_res and ai_res.get("reply"):
        r = ai_res["reply"].strip()
        if "+7 927" not in r:
            r += "\n📞 Отдел расчёта DEKOR-23 (Краснодар): +7 927 117-92-01 / +7 937 225-74-78"
        return r

    if _is_horeca_request(text):
        return (
            "Здравствуйте! Производственное бюро DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6).\n"
            "Изготавливаем на высокоточном ЧПУ премиальную сервировочную посуду из цельного массива ясеня для ресторанов, стейк-хаусов и баров:\n"
            "• Стейк-доски, шашлычные подносы с гастроёмкостями, менажницы и поворотные сеты (от 3 400 до 6 800 ₽);\n"
            "• Многоступенчатая пропитка пищевым маслом с пчелиным воском + глубокая 3D-гравировка логотипа вашего заведения;\n"
            "• Оптовые скидки при заказе от 10 и 30 единиц, отправка по всей России.\n"
            "Прикрепляем фото наших выполненных серий. Напишите нужное количество — подготовим расчёт и визуализацию с вашим логотипом!\n"
            "📞 Отдел продаж DEKOR-23: +7 927 117-92-01 / +7 937 225-74-78"
        )

    if _is_facade_request(text):
        return (
            "Здравствуйте! Производственное бюро DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6).\n"
            "Специализируемся на архитектурных 3D-фасадах, входных группах и промышленном раскрое алюминиевых композитных панелей (АКП):\n"
            "• Проектирование и изготовление объёмных полигональных 3D-фасадов, кассет, козырьков, заборов и ворот с архитектурной LED-подсветкой (от 12 000 ₽/м²);\n"
            "• Высокоточный ЧПУ-раскрой и V-пазовка АКП на крупноформатном столе 2000×4000 мм (45–50 ₽/м.п.) без сколов и перекосов;\n"
            "• Собственный инженерный отдел — делаем развёртки по вашим чертежам или замерам объекта.\n"
            "Прикрепляем фото наших реальных 3D-фасадов и ворот с подсветкой. Пришлите развёртку или размеры — просчитаем смету за 15 минут!\n"
            "📞 Инженерный отдел DEKOR-23: +7 927 117-92-01 / +7 937 225-74-78"
        )

    return (
        "Здравствуйте! Производственное бюро DEKOR-23 (Краснодар, ул. им. Котлярова Н.С., 6).\n"
        "Выполняем промышленную ЧПУ-фрезеровку, раскрой листовых материалов и термовакуумную формовку акрилового камня:\n"
        "• Рабочее поле станка 2000×4000 мм — раскрой АКП (45–50 ₽/м.п.), ПВХ (от 40 ₽/м.п.), акрила, фанеры, латуни и композита;\n"
        "• Изготовление бесшовных и радиусных подоконников, столешниц, интерьерных 3D-перегородок и дизайнерских светильников;\n"
        "• Работаем строго по ТЗ и чертежам (DXF/CDR/DWG), соблюдаем сроки сдачи объекта.\n"
        "Пришлите макет или размеры в ответ — оперативно сделаем расчёт стоимости и сроков!\n"
        "📞 Отдел расчёта DEKOR-23: +7 927 117-92-01 / +7 937 225-74-78"
    )


generate_auto_reply = get_clean_pitch
