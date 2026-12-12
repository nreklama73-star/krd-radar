import os
import re
import json
import time

HISTORY_FILE = "history.txt"
GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()

QUICK_STOP = [
    "#реклама", "о рекламодателе", "erid=", "erid:", "ya.cc/t/",
    "ваканси", "резюме", "ищу работу", "разнорабоч", "требуются", "требуется",
    "фасадчики", "фасадчиков", "монтажники", "монтажников", "смена", "зп ", "зарплат",
    "гороскоп", "яндекс ед", "промокод", "толстовк", "куртк", "спортивные штаны",
    "кухонных ножей", "дамасской стали", "фитнес-подписк", "welcome to",
    "44-фз", "223-фз", "госзакуп", "дайджест недели",
    " сво ", " всу ", "депутат", "показываем реальный кейс", "кухонный гарнитур",
    "tg_analytics_bot", "парфюм", "косметик", "конфет", "сладкие подарки", "сертификат на"
]

TOPIC_HINTS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "кассет", "вентфасад", "нвф", "полигональн", "входную группу", "козырек", "козырёк",
    "обшивк", "облицовк",
    "акрил", "оргстекл", "пвх", "полистирол", "поликарбонат",
    "фанер", "массив", "столяр",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон", "сувенир", "ключниц", "подсвечник",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "резк", "гравировк"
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
    if elapsed < 4.2:
        time.sleep(4.2 - elapsed)

    prompt = (
        "Ты — менеджер по продажам ЧПУ-производства и мастерской «DEKOR-KRD» в Краснодаре.\n"
        "Наши услуги: ЧПУ-раскрой и пазовка АКП (композита, от 50 руб/м.п.), резка ПВХ, акрила, полистирола, фанеры и массива, "
        "изготовление вывесок, лайтбоксов, табличек, объемных букв, входных групп и козырьков, "
        "проектирование и сборка 3D-фасадов из АКП, а также изготовление фотозон, ключниц, сувениров и изделий из дерева/фанеры/акрила на заказ. Работаем без выходных.\n\n"
        "Проанализируй сообщение. Ищет ли автор исполнителя, чтобы ЗАКАЗАТЬ или КУПИТЬ на заказ изделие, декор или резку?\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false): вакансии и поиск рабочих, рекламу с erid/#реклама, магазины готовых товаров, "
        "новости, приветствия ботов, а также посты других мастеров/цехов, которые сами предлагают свои услуги.\n\n"
        "Ответь СТРОГО в формате JSON без markdown:\n"
        '{"is_lead": true/false, "category": "краткая категория", "reply": "живой вежливый ответ клиенту от лица DEKOR-KRD (2-3 предложения, с призывом скинуть макет, фото или размеры)"}\n\n'
        f"Текст сообщения:\n{text[:1000]}"
    )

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
        print(f"[ИИ-Анализатор] Пропуск ИИ ({_AI_FAIL_STREAK}/3): {e}")
        if _AI_FAIL_STREAK >= 3:
            print("[ИИ-Анализатор] Сервер ИИ перегружен — переключаюсь на быстрый локальный фильтр до конца цикла.")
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

    ai_res = ask_gemini(text)
    if ai_res is not None:
        is_lead = bool(ai_res.get("is_lead"))
        if not is_lead and len(_REJECTED_SAMPLES) < 5:
            _REJECTED_SAMPLES.append(text[:140])
        return is_lead

    if len(t) > 550:
        return False

    order_signals = [
        "?", "ищу", "ищем", "нужен", "нужна", "нужно", "нужны",
        "подскаж", "посоветуй", "кто режет", "кто делает", "кто может",
        "кто занимается", "где раскроить", "где фрезернуть", "на расчет", "на расчёт",
        "заказать", "сколько стоит", "цена", "порезать", "фрезернуть", "раскроить",
        "сделать", "изготовить", "обшить", "облицевать", "макет", "чертеж", "чертёж",
        "размеры", "срочно", "подрядчик", "субподряд", "куплю"
    ]
    return any(sig in t for sig in order_signals)

def is_safe_for_auto_reply(text):
    if not is_relevant(text):
        return False
    t = text.lower()
    if len(t) < 25 or len(t) > 650:
        return False
    forbidden = ["продам", "продаю", "распродажа", "скидка", "акция", "прайс", "наш цех", "свой цех", "#реклама", "erid"]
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
        "режем и фрезеруем АКП (от 50 ₽/м), ПВХ, акрил, фанеру, изготавливаем 3D-фасады, вывески и изделия на заказ, работаем без выходных. "
        "Пришлите макет или размеры — оперативно сделаю расчёт!"
    )

def detect_category(text):
    ai_res = ask_gemini(text)
    cat_title = ai_res.get("category") if (ai_res and ai_res.get("category")) else "🎯 Целевой запрос"
    pitch = get_clean_pitch(text)
    return f"🤖 *{cat_title}*\n\n💬 *Ответ менеджера:*\n`{pitch}`"
