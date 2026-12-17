import os
import html
import time
import urllib.request
import urllib.parse
import urllib.error
from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TG_BOT_TOKEN") or ""
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID") or os.environ.get("TG_CHAT_ID") or ""

DEFAULT_PHOTO_FACADE = "https://dekor-23.ru/images/facade-grey.jpg"
DEFAULT_PHOTO_HORECA = "https://dekor-23.ru/images/horeca-1.jpg"


def esc(text):
    return html.escape(str(text or ""), quote=False)


def _post_tg(method, payload, timeout=15):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    data = urllib.parse.urlencode(payload).encode("utf-8")
    try:
        urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout)
        return True, ""
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, f"{e} | Ответ TG: {err_body}"
    except Exception as e:
        return False, str(e)


def _split_text(text, max_len=3900):
    if len(text) <= max_len:
        return [text]
    chunks = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, max_len)
        if split_at == -1:
            split_at = max_len
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("Внимание: не заданы BOT_TOKEN или CHAT_ID")
        return

    for chunk in _split_text(text):
        ok, err = _post_tg("sendMessage", {
            "chat_id": CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        })
        if not ok:
            print(f"Ошибка HTML ({err}), отправляю обычным текстом")
            plain = (chunk.replace("<b>", "").replace("</b>", "")
                          .replace("<code>", "").replace("</code>", ""))
            ok2, err2 = _post_tg("sendMessage", {
                "chat_id": CHAT_ID,
                "text": html.unescape(plain),
                "disable_web_page_preview": True
            })
            if not ok2:
                print(f"Ошибка отправки в Telegram: {err2}")
        time.sleep(0.4)


def send_telegram_photo(photo_url, caption):
    if not BOT_TOKEN or not CHAT_ID:
        print("Внимание: не заданы BOT_TOKEN или CHAT_ID")
        return

    if len(caption) <= 1020:
        ok, err = _post_tg("sendPhoto", {
            "chat_id": CHAT_ID,
            "photo": photo_url,
            "caption": caption,
            "parse_mode": "HTML"
        }, timeout=20)
        if ok:
            return
        print(f"Ошибка sendPhoto с подписью ({err}), отправляю фото и текст раздельно")

    ok_photo, err_photo = _post_tg("sendPhoto", {
        "chat_id": CHAT_ID,
        "photo": photo_url
    }, timeout=20)
    if not ok_photo:
        print(f"Не удалось отправить фото ({err_photo})")
    else:
        time.sleep(0.5)

    send_telegram(caption)


def format_b2b_card(lead):
    c = lead["contacts"]
    short_pitch = lead["pitch"][:500]
    pitch_encoded = urllib.parse.quote(short_pitch)
    lines = [
        "🎯 <b>НОВЫЙ ПОТЕНЦИАЛЬНЫЙ КЛИЕНТ (B2B)</b>",
        f"🏢 <b>Компания:</b> {esc(lead['title'])}",
        f"📌 <b>Ниша:</b> {esc(lead['niche'])}",
        f"🌐 <b>Канал:</b> {esc(lead['url'])}",
        ""
    ]
    if c["phones"]:
        lines.append("📞 <b>Телефон:</b> " + ", ".join(f"+{esc(p)}" for p in c["phones"]))
    if c["wa"]:
        wa_num = c["wa"][0]
        lines.append(f"💬 <b>WhatsApp (1 клик с текстом):</b> https://wa.me/{wa_num}?text={pitch_encoded}")
    elif c["phones"]:
        wa_num = c["phones"][0]
        lines.append(f"💬 <b>WhatsApp (по номеру):</b> https://wa.me/{wa_num}?text={pitch_encoded}")
    if c["tg"]:
        tg_user = c["tg"][0]
        lines.append(f"✈️ <b>Telegram:</b> https://t.me/{esc(tg_user)}")
    if c["emails"]:
        lines.append("✉️ <b>Email:</b> " + ", ".join(esc(e) for e in c["emails"]))

    lines.extend([
        "",
        "📝 <b>Готовое КП (нажмите чтобы скопировать):</b>",
        f"<code>{esc(lead['pitch'])}</code>"
    ])
    return "\n".join(lines)


def main():
    print("=== Запуск системы поиска и продаж DEKOR-KRD ===")
    seen = load_history()

    results_tg = run_tg_scout(seen) or []
    results_web = run_web_scout(seen) or []
    all_hot = results_tg + results_web

    for source, link, snippet in all_hot:
        msg = (
            f"🔥 <b>ГОРЯЧИЙ ЗАПРОС</b>\n{esc(source)}\n\n"
            f"📝 <b>Текст:</b>\n{esc(snippet)}\n\n"
            f"🔗 <a href=\"{esc(link)}\">Открыть источник</a>"
        )
        send_telegram(msg)
        time.sleep(1.2)

    save_history(seen)

    b2b_leads = run_b2b_hunter(seen) or []
    for lead in b2b_leads:
        card = format_b2b_card(lead)
        photo_url = lead.get("photo") or (
            DEFAULT_PHOTO_HORECA if "HoReCa" in lead.get("niche", "") else DEFAULT_PHOTO_FACADE
        )
        send_telegram_photo(photo_url, card)
        time.sleep(1.5)

    save_history(seen)

    summary = (
        f"Итог цикла DEKOR-KRD:\n"
        f"• Горячие запросы: {len(all_hot)} (TG: {len(results_tg)}, Форумы: {len(results_web)})\n"
        f"• Найдено новых B2B-клиентов с КП: {len(b2b_leads)}"
    )
    print(summary)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and len(all_hot) == 0 and len(b2b_leads) == 0:
        send_telegram(f"🛠 Тестовый запуск завершен.\n{esc(summary)}")


if __name__ == "__main__":
    main()
