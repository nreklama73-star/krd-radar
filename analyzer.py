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
    "фанер", "массив", "столяр", "дерев",
    "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "объемные буквы", "объёмные буквы", "световой короб", "лайтбокс",
    "табличк", "стенд", "ресепшн", "фотозон", "новогодн", "подарок", "подарк", "сувенир",
    "ключниц", "подсвечник", "винн",
    "чпу", "фрезер", "раскро", "пазовк", "развертк", "резк", "гравировк"
]

_AI_CACHE = {}
_GENAI_CLIENT = None
_LAST_AI_CALL_TS = 0.0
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
    global _LAST_AI_CALL_TS
    if text in _AI_CACHE:
        return _AI_CACHE[text]

    client = _get_client()
    if not client:
        return None

    elapsed = time.time() - _LAST_AI_CALL_TS
    if elapsed < 4.5:
        time.sleep(4.5 - elapsed)

    prompt = (
        "Ты — менеджер по продажам ЧПУ-производства и мастерской «DEKOR-KRD» в Краснодаре.\n"
        "Наши услуги: ЧПУ-раскрой и пазовка АКП (композита, от 50 руб/м.п.), резка ПВХ, акрила, полистирола, фанеры и массива дерева, "
        "изготовление вывесок, лайтбоксов, табличек, объемных букв, входных групп и козырьков, "
        "проектирование и сборка 3D-фасадов из АКП, а также изготовление нестандартных подарков, новогоднего декора, фотозон, "
        "ключниц, винных стоек и изделий из дерева/фанеры/акрила на заказ (в т.ч. с подсветкой). Работаем без выходных.\n\n"
        "Проанализируй сообщение. Ищет ли автор исполнителя, чтобы ЗАКАЗАТЬ или КУПИТЬ на заказ изделие, подарок, декор или резку, которые можно сделать на ЧПУ-станке или в столярно-рекламной мастерской?\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false): вакансии и поиск рабочих, рекламу с erid/#реклама, магазины готового ширпотреба, "
        "поиск косметики/одежды/продуктов, новости, приветствия ботов, а также посты других мастеров/цехов, которые сами предлагают свои услуги.\n\n"
        "Ответь СТРОГО в формате JSON без markdown:\n"
        '{"is_lead": true/false, "category": "краткая категория", "reply": "живой вежливый ответ клиенту от лица DEKOR-KRD (2-3 предложения, с предложением изготовить на заказ по идее или фото)"}\n\n'
        f"Текст сообщения:\n{text[:1000]}"
    )

    models_to_try = ["gemini-3.5-flash-lite"]

    for model_name in models_to_try:
        for attempt in range(2):
            try:
                _LAST_AI_CALL_TS = time.time()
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
                    print(f"[ИИ-Анализатор] {model_name} занята (попытка {attempt+1}/2), жду 8 сек...")
                    time.sleep(8)
                    continue
                print(f"[ИИ-Анализатор] Ошибка ({model_name}): {e}")
                break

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

    if any(w in t for w in ["подарок", "подарк", "сувенир", "новогодн", "фотозон"]):
        intent_words = ["ищу", "ищем", "нужен", "нужна", "нужно", "подскаж", "посоветуй", "где заказать", "кто делает", "кто может", "куплю", "на заказ", "?"]
        if not any(iw in t for iw in intent_words):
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
        "изготавливаем изделия из дерева, фанеры, акрила и композита на заказ, а также вывески и 3D-декор, работаем без выходных. "
        "Пришлите идею, фото или размеры — оперативно сделаю расчёт!"
    )

def detect_category(text):
    ai_res = ask_gemini(text)
    cat_title = ai_res.get("category") if (ai_res and ai_res.get("category")) else "🎯 Целевой запрос"
    pitch = get_clean_pitch(text)
    return f"🤖 *{cat_title}*\n\n💬 *Ответ менеджера:*\n`{pitch}`"
