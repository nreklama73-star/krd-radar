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
    "наше производство", "собственное производство", "услуги фрезеровки", "выполним раскрой"
] + HARD_STOP_WORDS))

FOREIGN_CITIES = [
    "москв", "мск", "спб", "питер", "санкт-петербург", "красноярск", "новосибирск",
    "екатеринбург", "екб", "казан", "нижний новгород", "челябинск", "самар",
    "омск", "ростов-на-дону", "уфа", "перм", "воронеж", "волгоград",
    "тюмен", "иркутск", "хабаровск", "владивосток", "минск", "алматы", "астана"
]

LOCAL_REGIONS = [
    "краснодар", "крд", "кубан", "адыге", "яблоновск", "энем", "новой адыге",
    "сочи", "адлер", "новороссийск", "анап", "геленджик", "армавир", "туапсе",
    "ейск", "кропоткин", "славянск-на-кубани", "тимашевск", "белореченск",
    "горячий ключ", "крымск", "темрюк", "динск", "северск"
]

HORECA_KEYWORDS = [
    "стейк-доск", "доски для стейк", "доски для подач", "доска для подач",
    "шашлычн", "блюдо для шашлык", "поднос из дерев", "деревянный поднос",
    "деревянные поднос", "менажниц", "пашотниц", "платтер", "посуда из дерев",
    "деревянная посуд", "деревянную посуд", "посуда из ясен", "доски из ясен",
    "доски из дуб", "разделочные доски опт", "доски с логотип", "гравировка на доск",
    "для ресторана", "для кафе", "для гриль", "для бургерн", "horeca", "хорека"
]

CNC_KEYWORDS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "фасадн", "вентфасад", "нвф", "полигональн",
    "входную группу", "козырек", "козырёк", "обшивк", "облицовк",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "мдф", "лдсп", "массив", "латун", "дюрал",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "лазерн", "гравировк"
]

TOPIC_HINTS = CNC_KEYWORDS + HORECA_KEYWORDS

CONVERSATIONAL_SIGNALS = [
    "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "необходимо",
    "подскажите", "посоветуйте", "кто режет", "кто делает", "кто занимается",
    "кто вырежет", "кто отфрезерует", "кто раскроит", "кто изготовит",
    "где заказать", "где вырезать", "где раскроить", "почем", "почём", "сколько стоит",
    "срочно", "выручайте", "макет", "dxf", "cdr", "dwg", "м.п",
    "заказать", "изготовить", "вырезать", "раскроить", "фрезернуть",
    "отфрезеровать", "порезать", "выгравировать", "просчитать",
    "расчет", "расчёт", "подрядчик", "субподряд", "партию", "оптом", "тираж"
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
        for item in sorted(list(seen))[-8000:]:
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
    t = t.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'")
    return re.sub(r"\s+", " ", t).strip()

def _passes_prefilter(text: str) -> bool:
    t = text.lower()
    if len(t) < 18 or len(t) > 2200:
        return False
    if any(sw in t for sw in QUICK_STOP):
        return False
    is_horeca = _is_horeca_request(t)
    if not is_horeca:
        has_foreign = any(fc in t for fc in FOREIGN_CITIES)
        has_local = any(lr in t for lr in LOCAL_REGIONS)
        if has_foreign and not has_local:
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
    if elapsed < 2.2:
        time.sleep(2.2 - elapsed)

    prompt = (
        "Ты — строгий B2B-менеджер ЧПУ-производства «DEKOR-KRD» в Краснодаре.\n"
        "Наши ДВА главных направления:\n"
        "1) ЧПУ-раскрой и V-пазовка АКП (45–50 ₽/м.п.), резка ПВХ (от 40 ₽/м.п.), акрила, фанеры, МДФ, массива (поле 2000×4000 мм), 3D-фасады (от 12 000 ₽/м²) — Краснодар, край, ЮФО.\n"
        "2) Сервировочная посуда из массива ясеня для ресторанов, кафе и баров (стейк-доски, шашлычные подносы, менажницы, от 3 400 до 6 800 ₽, скидки от 10 и 30 шт., гравировка логотипа) — доставка по РФ.\n\n"
        "Оцени сообщение. ОДОБРЯЙ (is_lead: true) ТОЛЬКО если автор ИЩЕТ исполнителя/производство, чтобы ЗАКАЗАТЬ раскрой, 3D-фасад, ЧПУ-резку, вывеску или партию деревянной посуды/досок/подносов.\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false): рекламу цехов/конкурентов, вакансии, поиск сотрудников, продажу б/у вещей, новости, чужие города (Москва, СПб, Красноярск и др.) для услуг резки.\n"
        "Ответ СТРОГО JSON:\n"
        '{"is_lead": true/false, "category": "Заказ: ЧПУ/Фасады или Заказ: Посуда HoReCa", "reply": "вежливое КП 2-3 предложения с ценами DEKOR-KRD, ссылкой https://dekor-23.ru и призывом прислать макет/ТЗ"}\n\n'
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

def is_relevant_lead(text: str) -> bool:
    return is_relevant(text)

def detect_category(text: str) -> str:
    ai_res = _AI_CACHE.get(text)
    if ai_res and ai_res.get("category"):
        return f"🔥 {ai_res['category']}"
    if _is_horeca_request(text):
        return "🍽 Запрос: Посуда из дерева / HoReCa"
    return "⚡ Запрос: ЧПУ-раскрой / 3D-фасады"

def is_safe_for_auto_reply(text: str) -> bool:
    ai_res = _AI_CACHE.get(text)
    if not ai_res or ai_res.get("is_lead") is not True:
        return False
    reply = (ai_res.get("reply") or "").strip()
    return len(reply) >= 30

def get_clean_pitch(text: str) -> str:
    ai_res = _AI_CACHE.get(text)
    if ai_res and ai_res.get("reply"):
        r = ai_res["reply"].strip()
        if "dekor-23.ru" not in r.lower():
            r += " Подробнее: https://dekor-23.ru"
        return r
    if _is_horeca_request(text):
        return (
            "Здравствуйте! Мастерская DEKOR-KRD (Краснодар): изготавливаем на ЧПУ сервировочную посуду из массива ясеня "
            "(стейк-доски, шашлычные подносы, менажницы, от 3 400 до 6 800 ₽, скидки от 10 и 30 шт.) с пропиткой маслом и воском и гравировкой вашего логотипа. "
            "Примеры работ: https://dekor-23.ru/horeca.html — подскажем по срокам и тиражу!"
        )
    return (
        "Здравствуйте! Цех DEKOR-KRD в Краснодаре: ЧПУ-раскрой и V-пазовка АКП (45–50 ₽/м.п.), резка ПВХ (от 40 ₽/м.п.), акрила, фанеры и МДФ "
        "на столе 2000×4000 мм, 3D-фасады под ключ (от 12 000 ₽/м²). Пришлите макет или размеры на https://dekor-23.ru/#cnc-facade — посчитаем за 15 минут!"
    )

def generate_auto_reply(text: str) -> str:
    return get_clean_pitch(text)
