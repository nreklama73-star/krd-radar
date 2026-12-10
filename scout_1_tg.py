import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from analyzer import clean_text, is_relevant, detect_category

CHANNELS = [
    "vsem_podryad",
    "metallportal",
    "metalloobrabotku",
    "zakaz_chpu",
    "chpu_zakazy",
    "zakazy_reklama",
    "reklama_zakaz_rf",
    "stroika_zakaz_krd",
    "subpodryad_krd",
    "dizain_otdelka_krd",
    "stroitelstvo_krasnodar",
    "reklama_krasnodar",
    "sochi_stroika_remont",
    "gelendzhik_stroika",
    "anapa_stroika_remont",
    "novorossiysk_stroika",
    "arhitektura_zakaz",
    "fasad_zakaz"
]

MAX_AGE_HOURS = 48

def run_tg_scout(seen):
    found = []
    now = datetime.now(timezone.utc)
    tg_host = ".".join(["t", "me"])
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    }

    for channel in CHANNELS:
        url = f"https://{tg_host}/s/{channel}"
        try:
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"[Разведчик 1 - TG] Пропуск канала @{channel}: {e}")
            continue

        messages = html.split('class="tgme_widget_message_wrap')
        for block in messages[1:]:
            post_match = re.search(r'data-post="([^"]+)"', block)
            dt_match = re.search(r'datetime="([^"]+)"', block)
            text_match = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.S)

            if not post_match or not text_match:
                continue

            post_id = post_match.group(1)
            link = f"https://{tg_host}/{post_id}"
            if link in seen:
                continue

            if dt_match:
                try:
                    post_dt = datetime.fromisoformat(dt_match.group(1).replace("Z", "+00:00"))
                    if now - post_dt > timedelta(hours=MAX_AGE_HOURS):
                        continue
                except Exception:
                    pass

            text = clean_text(text_match.group(1))
            if is_relevant(text):
                seen.add(link)
                cat = detect_category(text)
                found.append((f"{cat}\n📍 Источник: Telegram (@{channel})", link, text[:500]))

        time.sleep(0.3)

    print(f"[Разведчик 1 - TG] Проверено каналов: {len(CHANNELS)}, найдено: {len(found)}")
    return found
