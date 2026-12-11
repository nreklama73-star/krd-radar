import os
import re
import json
import urllib.request

HISTORY_FILE = "history.txt"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or ""

# Первичный широкий фильтр (отсекает только явный мусор, остальное проверяет ИИ)
QUICK_STOP = [
    "ваканси", "резюме", "ищу работу", "разнорабоч", "гороскоп", "яндекс ед",
    "промокод", "толстовк", "куртк", "спортивные штаны", "мужской одежд",
    "женской одежд", "обувь", "кроссовк", "металлокассет", "оцинков",
    "черный металл", "мдф", "лдсп", "памятник", "ритуальн", "44-фз", "223-фз", "госзакуп"
]

TOPIC_HINTS = [
    "композит", "акп", "алюкобонд", "алтек", "билдэкс", "дибонд",
    "кассет", "вентфасад", "нвф", "полигональн", "фасад", "входн",
    "акрил", "оргстекл", "пвх", "пластик", "полистирол", "поликарбонат",
    "фанер", "искусственный камень", "акриловый камень", "подоконник", "столешниц",
    "вывеск", "букв", "короб", "чпу", "фрезер", "раскро", "пазовк", "развертк", "реклам"
]

_AI_CACHE = {}

def load_history(filename=HISTORY_FILE):
    if not os.path.exists(filename):
        return set()
    with open(filename, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_history(seen, filename=HISTORY_FILE):
    with open(filename, "w", encoding="utf-8") as f:
        for item in sorted(list(seen))[-3000:]:
            f.write(item + "\n")

def clean_text(raw):
    text = re.sub(r"<[^>]+>", " ", str(raw))
    text = text.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'")
    text = re.sub(r"\s+", " ", text).strip()
    return text

def ask_gemini(text):
    """Спрашивает нейросеть Gemini: реальный ли это заказчик и какой ответ ему написать"""
    if text in _AI_CACHE:
        return _AI_CACHE[text]

    if not GEMINI_API_KEY:
        return None

    prompt = (
        "Ты — опытный менеджер по продажам ЧПУ-производства «Декор 23» в Краснодаре.\n"
        "Наши услуги: ЧПУ-раскрой и пазовка АКП (композита, от 50 руб/м.п.), резка ПВХ, акрила, полистирола, фанеры, "
        "изготовление вывесок и объемных букв, проектирование и сборка фасадных кассет из АКП (в т.ч. 3D/полигональных, удаленно по РФ), "
        "изделия из искусственного акрилового камня. Стол 2000x4000 мм, работаем 24/7 без выходных.\n\n"
        "Проанализируй сообщение из сети. Является ли автор ПОТЕНЦИАЛЬНЫМ ЗАКАЗЧИКОМ наших услуг?\n"
        "СТРОГО ОТКЛОНЯЙ (is_lead: false):\n"
        "- Вакансии и поиск монтажников/рабочих/операторов\n"
        "- Продажу одежды, техники, картин, готовых товаров, недвижимости\n"
        "- Саморекламу других рекламных агентств и ЧПУ-цехов\n"
        "- Новости, происшествия, гороскопы\n"
        "- Монтаж фасадов в других регионах (кроме Краснодарского края/ЮФО), если там не требуется проектирование/развертка/раскрой.\n\n"
        "Ответь СТРОГО в формате JSON без markdown-обертки:\n"
        '{"is_lead": true/false, "category": "краткая категория", "reply": "живой вежливый ответ клиенту от лица Декор 23 (2-3 предложения, без воды, с призывом скинуть макет или размеры в чат)"}\n\n'
        f"Текст сообщения:\n{text[:1000]}"
    )

    url = f"https://googleapis.com{GEMINI_API_KEY}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2}
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
        data = json.loads(raw)
        ans = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        ans = ans.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(ans)
        _AI_CACHE[text] = parsed
        return parsed
    except Exception as e:
        print(f"[ИИ-Анализатор] Ошибка запроса к Gemini: {e}")
        return None

def is_relevant(text):
    t = text.lower()
    if len(t) < 15:
        return False
    if any(stop in t for stop in QUICK_STOP):
        return False
    if not any(hint in t for hint in TOPIC_HINTS):
        return False

    ai_res = ask_gemini(text)
    if ai_res is not None:
        return bool(ai_res.get("is_lead"))

    # Резервная логика, если API временно недоступен
    actions = ["ищу", "нужен", "нужна", "нужно", "подскаж", "посоветуй", "кто режет", "кто делает", "раскро", "фрезер", "пазовк", "развертк", "?"]
    return any(a in t for a in actions)

def is_safe_for_auto_reply(text):
    if not is_relevant(text):
        return False
    t = text.lower()
    if len(t) > 700:
        return False
    forbidden = ["продам", "продаю", "распродажа", "скидка", "акция", "прайс", "наш цех", "свой цех", "собственное производство"]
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
        "Здравствуйте! Увидел ваш запрос. У нас свой ЧПУ-цех в Краснодаре (стол 2000×4000 мм): "
        "режем и фрезеруем АКП (от 50 ₽/м.п.), ПВХ, акрил, фанеру, делаем кассеты и вывески, работаем без выходных. "
        "Пришлите макет или размеры сюда в чат — оперативно сделаю расчет!"
    )

def detect_category(text):
    ai_res = ask_gemini(text)
    cat_title = ai_res.get("category") if (ai_res and ai_res.get("category")) else "🎯 Целевой запрос (ИИ-отбор)"
    pitch = get_clean_pitch(text)
    return f"🤖 *{cat_title}*\n\n💬 *Ответ ИИ-менеджера:*\n`{pitch}`"
