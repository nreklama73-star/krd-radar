import os
import re
import json
import time
import hashlib
import urllib.request
import urllib.error

GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()
OPENROUTER_API_KEY = (os.environ.get("OPENROUTER_API_KEY") or "").strip()

MODEL_CHAIN = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash"
]

MAX_AI_CALLS_PER_RUN = 45
REQUEST_DELAY_SEC = 2.0

STATS = {
    "total_checked": 0,
    "prefilter_dropped": 0,
    "ai_sent": 0,
    "ai_approved": 0,
    "ai_rejected": 0,
    "ai_errors": 0,
    "fallback_approved": 0,
    "logged_errors": 0,
    "quota_exhausted": False
}

TOPIC_HINTS = (
    "фрезер", "чпу", "раскрой", "резк", "композит", "акп", "алюкобонд", "дибонд",
    "фасад", "кассет", "вентфасад", "входн", "групп", "облицовк", "обшивк", "обшить", "козырек", "козырёк",
    "вывеск", "букв", "лайтбокс", "кронштейн", "стел", "пилон", "наружн", "неон", "логотип",
    "акрил", "оргстекл", "пвх", "поликарбонат", "фанер", "мдф", "массив", "ясен", "дуб",
    "акриловый камень", "искусственный камень", "столешниц", "подоконник", "мойк", "барн", "ресепшн", "остров",
    "доск", "стейк", "подач", "менажниц", "поднос", "horeca", "хорека", "ресторан", "кафе", "кофейн",
    "гравировк", "табличк", "указател", "перегородк", "рейк", "декор", "лепнин"
)

CONVERSATIONAL_SIGNALS = (
    "ищу", "ищем", "нужен", "нужна", "нужно", "нужны", "требует", "посоветуй", "подскаж",
    "кто ", "где ", "скольк", "цен", "стоим", "расчет", "расчёт", "просчит", "смет",
    "заказ", "сдела", "изготов", "выреза", "раскро", "фрезерн", "подрядчик", "мастер", "цех",
    "срочн", "объем", "объём", "кв.м", "м2", "шт", "чертеж", "чертёж", "макет", "тз", "кп",
    "контакты", "бригад", "производств", "поставщик", "пореза", "выпил"
)

HARD_STOP = (
    "ваканси", "требуется оператор", "ищу работу", "резюме", "сдам квартир", "сниму квартир",
    "продам гараж", "ипотек", "кредит", "ставк", "казино", "крипт", "заработок в интернете",
    "ресниц", "маникюр", "шугаринг", "авторазбор", "шиномонтаж",
    "принимаем заказы на раскрой", "изготовим на заказ", "собственный цех", "оказываем услуги",
    "на прошлой неделе смонтировали", "в чём разница", "в чем разница", "подводные камни",
    "гороскоп", "по восточному календарю", "символизирует", "интересные факты",
    "литературн", "конкурс", "мини рассказ", "рассказ", "стих", "поэм", "сказк", "глава ",
    "фанфик", "пролог", "эпилог", "персонаж", "сценари", "роман ", "повест"
)

PORTFOLIO_MAP = {
    "facade": ["portfolio/facade_3d.jpg", "portfolio/gates_led.jpg", "portfolio/cnc_cut.jpg"],
    "cnc": ["portfolio/cnc_cut.jpg", "portfolio/facade_3d.jpg"],
    "stone": ["portfolio/interior_stone.jpg"],
    "horeca": ["portfolio/horeca_wood.jpg"],
    "sign": ["portfolio/cnc_cut.jpg", "portfolio/gates_led.jpg"],
}

PITCH_TEMPLATES = {
    "facade": (
        "Здравствуйте! Производственно-инженерное бюро DEKOR-23 (Краснодар, ул. Котлярова, 6). "
        "Изготавливаем фасадные кассеты из АКП (в т.ч. 3D и с LED-подсветкой), выполняем ЧПУ-фрезеровку и V-пазовку композита (от 45 ₽/м.п., стол 2000×4000 мм). "
        "Сделаем расчёт по вашему ТЗ или чертежам за 15 минут. Тел./WhatsApp: +7 927 117-92-01"
    ),
    "stone": (
        "Здравствуйте! Производственно-инженерное бюро DEKOR-23 (Краснодар). "
        "Изготавливаем столешницы, подоконники, барные стойки и дизайнерские светильники из искусственного (акрилового) камня методом термовакуумной формовки. "
        "Собственное производство, расчёт за 15 минут. Тел./WhatsApp: +7 927 117-92-01"
    ),
    "horeca": (
        "Здравствуйте! Производственно-инженерное бюро DEKOR-23 (Краснодар). "
        "Производим для ресторанов и кафе доски для подачи стейков, менажницы, подносы из массива ясеня и дуба с лазерной гравировкой вашего логотипа. "
        "Опт и мелкие партии. Тел./WhatsApp: +7 927 117-92-01"
    ),
    "sign": (
        "Здравствуйте! Производственно-инженерное бюро DEKOR-23 (Краснодар). "
        "Изготавливаем объёмные световые буквы, вывески, лайтбоксы и таблички на собственном ЧПУ-оборудовании (поле 2000×4000 мм). "
        "Быстрый расчёт и монтаж. Тел./WhatsApp: +7 927 117-92-01"
    ),
    "cnc": (
        "Здравствуйте! Производственно-инженерное бюро DEKOR-23 (Краснодар, ул. Котлярова, 6). "
        "Выполняем высокоточный ЧПУ-раскрой и фрезеровку АКП, фанеры, МДФ, ПВХ, акрила и массива (рабочее поле 2000×4000 мм). "
        "Присылайте макет — посчитаем стоимость за 15 минут. Тел./WhatsApp: +7 927 117-92-01"
    )
}


def clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r'\s+', ' ', str(text)).strip()


def get_text_fingerprint(text: str) -> str:
    cleaned = re.sub(r'[^а-яёa-z0-9]', '', (text or "").lower())
    if len(cleaned) < 20:
        return ""
    return hashlib.md5(cleaned[:250].encode("utf-8")).hexdigest()[:16]


def _classify_key(text: str) -> str:
    t = (text or "").lower()
    if any(w in t for w in ("кассет", "вентфасад", "фасад", "алюкобонд", "дибонд", "акп", "облицовк", "обшивк", "обшить", "козырек")):
        return "facade"
    if any(w in t for w in ("акриловый камень", "искусственный камень", "столешниц", "подоконник", "барн", "ресепшн")):
        return "stone"
    if any(w in t for w in ("доск", "стейк", "менажниц", "поднос", "ресторан", "кафе", "кофейн", "horeca", "посуд")):
        return "horeca"
    if any(w in t for w in ("вывеск", "букв", "лайтбокс", "табличк", "реклам", "входн", "неон", "логотип")):
        return "sign"
    return "cnc"


def detect_category(text: str) -> str:
    key = _classify_key(text)
    labels = {
        "facade": "🏗 Фасадные кассеты / АКП",
        "stone": "🪨 Искусственный камень",
        "horeca": "🍽 HoReCa / Изделия из дерева",
        "sign": "💡 Наружная реклама / Вывески",
        "cnc": "⚙️ ЧПУ-фрезеровка / Раскрой"
    }
    return labels.get(key, "⚙️ ЧПУ-фрезеровка / Раскрой")


def get_clean_pitch(text: str) -> str:
    return PITCH_TEMPLATES[_classify_key(text)]


def select_portfolio_photos(text: str) -> list:
    key = _classify_key(text)
    candidates = PORTFOLIO_MAP.get(key, [])
    return [p for p in candidates if os.path.exists(p)][:3]


def is_safe_for_auto_reply(text: str) -> bool:
    t = (text or "").lower()
    if any(w in t for w in ("тендер", "закупк", "44-фз", "223-фз", "резюме", "ваканси")):
        return False
    return any(w in t for w in ("ищу", "нужен", "нужна", "нужно", "кто делает", "кто фрезерует", "заказать", "просчитать"))


def _passes_prefilter(text: str) -> bool:
    t = (text or "").lower()
    if len(t) < 18 or len(t) > 1800:
        return False
    if any(sw in t for sw in HARD_STOP):
        return False
    has_topic = any(th in t for th in TOPIC_HINTS)
    has_intent = any(cs in t for cs in CONVERSATIONAL_SIGNALS)
    return has_topic and has_intent


def _log_api_error(msg: str):
    if STATS["logged_errors"] < 3:
        STATS["logged_errors"] += 1
        print(f"[ИИ-Анализатор | Ошибка API #{STATS['logged_errors']}] {msg}")


def _ask_openrouter(prompt: str):
    if not OPENROUTER_API_KEY:
        return None
    body = json.dumps({
        "model": "deepseek/deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": 30
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "User-Agent": "DEKOR-KRD-Radar/3.2"
    }
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=body, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ans = data["choices"][0]["message"]["content"].lower()
            return '"relevant": true' in ans or '"relevant":true' in ans or "true" in ans
    except Exception as e:
        _log_api_error(f"OpenRouter -> {type(e).__name__}: {e}")
        return None


def _ask_ai(text: str):
    prompt = (
        "Ты строгий фильтр коммерческих заявок для производственного цеха DEKOR-23 (Краснодар): "
        "ЧПУ-фрезеровка и раскрой (фанера, МДФ, ПВХ, акрил, композит АКП), фасадные кассеты, "
        "изделия из искусственного камня (столешницы, подоконники, барные стойки), вывески/входные группы, "
        "деревянная посуда и доски для HoReCa.\n"
        "Определи, ищет ли автор сообщения реального подрядчика, изготовление, раскрой или покупку этих изделий/услуг. "
        "Информационные статьи, советы, гороскопы, хвастовство мастеров о выполненных работах, рекламу конкурентов и вакансии СТРОГО отклоняй.\n"
        'Ответь строго JSON: {"relevant": true} или {"relevant": false}.\n\n'
        f"Текст:\n{text[:900]}"
    )

    if OPENROUTER_API_KEY:
        res = _ask_openrouter(prompt)
        if res is not None:
            return res

    if not GEMINI_API_KEY or STATS["quota_exhausted"]:
        return None

    time.sleep(REQUEST_DELAY_SEC)

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": 40,
            "responseMimeType": "application/json"
        }
    }).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "DEKOR-KRD-Radar/3.2"
    }

    last_err = ""
    for model in MODEL_CHAIN:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        req = urllib.request.Request(url, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                ans = data["candidates"][0]["content"]["parts"][0]["text"].lower()
                if '"relevant": true' in ans or '"relevant":true' in ans or "true" in ans:
                    return True
                return False
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")[:220]
            except Exception:
                pass
            last_err = f"{model} -> HTTP {e.code}: {err_body}"
            if e.code == 429:
                if "limit: 0" in err_body or "quota" in err_body.lower():
                    STATS["quota_exhausted"] = True
                    _log_api_error("Бесплатная квота Gemini исчерпана — переключаюсь на быстрый локальный фильтр.")
                    return None
                time.sleep(5)
            continue
        except Exception as e:
            last_err = f"{model} -> {type(e).__name__}: {e}"
            continue

    _log_api_error(last_err)
    STATS["ai_errors"] += 1
    return None


def _smart_fallback(text: str) -> bool:
    t = text.lower()
    if any(sw in t for sw in HARD_STOP):
        return False
    direct_ask_phrases = (
        "ищу подрядчика", "кто фрезерует", "нужна фрезеровка", "нужен раскрой",
        "заказать вывеску", "изготовление вывески на заказ", "нужен раскрой композита",
        "нужна фрезеровка композита", "заказать фасадные кассеты", "нужен монтаж вентфасада",
        "заказать входную группу", "нужно обшить фасад", "заказать доски для стейков",
        "доски для подачи заказать", "посуда для ресторана заказать", "менажницы оптом заказать",
        "заказать столешницу из искусственного камня", "заказать столешницу из акрилового камня"
    )
    return any(sp in t for sp in direct_ask_phrases)


def is_relevant(text: str) -> bool:
    STATS["total_checked"] += 1
    if not _passes_prefilter(text):
        STATS["prefilter_dropped"] += 1
        return False

    if STATS["ai_sent"] < MAX_AI_CALLS_PER_RUN and (OPENROUTER_API_KEY or (GEMINI_API_KEY and not STATS["quota_exhausted"])):
        STATS["ai_sent"] += 1
        verdict = _ask_ai(text)
        if verdict is True:
            STATS["ai_approved"] += 1
            return True
        if verdict is False:
            STATS["ai_rejected"] += 1
            return False

    if _smart_fallback(text):
        STATS["fallback_approved"] += 1
        return True
    return False


def print_ai_stats():
    print(
        f"[ИИ-Анализатор | Диагностика] Всего кандидатов: {STATS['total_checked']} | "
        f"Отсеяно префильтром: {STATS['prefilter_dropped']} | "
        f"Проверено ИИ: {STATS['ai_sent']} (Да: {STATS['ai_approved']}, Нет: {STATS['ai_rejected']}, Ошибок API: {STATS['ai_errors']}) | "
        f"Резерв: {STATS['fallback_approved']}"
    )
