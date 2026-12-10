import os
import re
import time
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

CHANNELS = [
    "vsem_podryad",
    "metallportal",
    "zakaz_chpu",
    "chpu_zakazy",
    "zakazy_reklama",
    "reklama_zakaz_rf",
    "stroika_zakaz_krd",
    "subpodryad_krd",
    "dizain_otdelka_krd",
    "stroitelstvo_krasnodar"
]

ACTION_ROOTS = [
    "ищу", "нужен", "нужна", "нужно", "нужны", "требует", "подскаж",
    "кто делает", "кто может", "сделат", "изготов", "заказат",
    "раскро", "распил", "резк", "выреза", "пореза", "фрезер",
    "согнут", "погнут", "гибк"
]

MATERIAL_ROOTS = [
    "композит", "акп", "алюкобонд", "акрил", "оргстекл", "пвх",
    "пластик", "полистирол", "фанер", "массив", "искусственн",
    "кассет", "входн", "вывеск", "букв", "перегородк",
    "подоконник", "столешниц", "стенд", "чпу", "3d"
]

STOP_WORDS = [
    "продам", "продаю", "продажа", "остатк", "купить лист",
    "ваканси", "резюме", "ищу работу", "требуется оператор",
    "памятник", "ритуальн", "надгроб",
    "мдф", "mdf", "дсп", "лдсп",
    "москв", "московск", "санкт-петербург", "спб", "екатеринбург",
    "генподряд", "оборотом от", "уличных светильников", "электромонтаж"
]

MAX_AGE_HOURS = 48


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("ВНИМАНИЕ: Не заданы TELEGRAM_BOT_TOKEN или CHAT_ID!")
        print(text)
        print("-" * 40)
        return
    base = "https://" + "api.telegram.org" + "/bot"
    url = base + BOT_TOKEN + "/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"Ошибка отправки в Telegram: {e}")


def is_relevant(text):
    t = text.lower()
    for stop in STOP_WORDS:
        if stop in t:
            return False
    has_action = any(root in t for root in ACTION_ROOTS)
    has_material = any(root in t for root in MATERIAL_ROOTS)
    return has_action and has_material


def check_channel(channel):
    prefix = "https://" + "t.me" + "/s/"
    url = prefix + channel
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"Не удалось открыть {channel}: {e}")
        return []

    blocks = re.findall(
        r'data-post="([^"]+)".*?datetime="([^"]+)".*?class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        html,
        re.S
    )

    found = []
    now = datetime.now(timezone.utc)

    for post_id, dt_str, raw_text in blocks:
        try:
            post_dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            if now - post_dt > timedelta(hours=MAX_AGE_HOURS):
                continue
        except Exception:
            pass

        clean_text = re.sub(r"<[^>]+>", " ", raw_text)
        clean_text = re.sub(r"\s+", " ", clean_text).strip()

        if is_relevant(clean_text):
            post_prefix = "https://" + "t.me" + "/"
            link = post_prefix + post_id
            found.append((link, clean_text[:450]))

    return found


def main():
    total = 0
    for ch in CHANNELS:
        matches = check_channel(ch)
        for link, snippet in matches:
            msg = f"🔥 Новый потенциальный заказ ({ch}):\n\n{snippet}\n\n🔗 Ссылка: {link}"
            send_telegram(msg)
            total += 1
            time.sleep(1)
    print(f"Проверка завершена. Найдено заявок: {total}")


if __name__ == "__main__":
    main()
