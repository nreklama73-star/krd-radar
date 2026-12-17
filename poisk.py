import os
import html
import time
import urllib.request
import urllib.parse
import urllib.error
from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter

try:
    from scout_5_tenders import run_tender_scout
except ImportError:
    run_tender_scout = None

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TG_BOT_TOKEN") or ""
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID") or os.environ.get("TG_CHAT_ID") or ""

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

def format_b2b_card(lead):
    c = lead["contacts"]
    pitch_text = lead["pitch"]
    if "dekor-23.ru" not in pitch_text.lower():
        pitch_text += "\nСайт: https://dekor-23.ru"
    pitch_encoded = urllib.parse.quote(pitch_text)
    lines = [
        "🎯 <b>ЖИВОЙ B2B-КЛИЕНТ (ПРОВЕРЕННЫЙ КОНТАКТ)</b>",
        f"🏢 <b>Компания:</b> {esc(lead['title'])}",
        f"📌 <b>Ниша:</b> {esc(lead['niche'])}",
        f"🌐 <b>Источник:</b> {esc(lead['url'])}",
        ""
    ]
    if c["phones"]:
        lines.append("📞 <b>Мобильный:</b> " + ", ".join(f"+{esc(p)}" for p in c["phones"]))
        primary_phone = c["phones"][0]
        lines.append(f"💬 <b>WhatsApp (в 1 клик):</b> https://wa.me/{primary_phone}?text={pitch_encoded}")
        lines.append(f"📲 <b>Telegram по номеру:</b> https://t.me/+{primary_phone}")
    if c["tg"]:
        tg_user = c["tg"][0]
        lines.append(f"✈️ <b>Telegram (ник):</b> https://t.me/{esc(tg_user)}")

    lines.extend([
        "",
        "📝 <b>Текст КП (нажмите, чтобы скопировать):</b>",
        f"<code>{esc(pitch_text)}</code>"
    ])
    return "\n".join(lines)

def main():
    print("=== Запуск системы поиска клиентов DEKOR-KRD ===")
    seen = load_history()

    results_tg = run_tg_scout(seen) or []
    results_vk = run_vk_scout(seen) or []
    results_web = run_web_scout(seen) or []
    results_tenders = run_tender_scout(seen) if run_tender_scout else []
    all_hot = results_tg + results_vk + results_web + results_tenders

    for source, link, snippet in all_hot:
        msg = (
            f"🔥 <b>ГОРЯЧИЙ ЗАКАЗЧИК</b>\n{esc(source)}\n\n"
            f"📝 <b>Запрос:</b>\n{esc(snippet)}\n\n"
            f"🔗 <a href=\"{esc(link)}\">Перейти к заявке</a>"
        )
        send_telegram(msg)
        time.sleep(1.2)

    save_history(seen)

    b2b_leads = run_b2b_hunter(seen) or []
    for lead in b2b_leads:
        card = format_b2b_card(lead)
        send_telegram(card)
        time.sleep(1.2)

    save_history(seen)

    summary = (
        f"Итог цикла DEKOR-KRD:\n"
        f"• Горячие заявки: {len(all_hot)} (TG: {len(results_tg)}, VK: {len(results_vk)}, Веб: {len(results_web)}, Тендеры: {len(results_tenders)})\n"
        f"• Новые B2B-контакты (мобильный/TG): {len(b2b_leads)}"
    )
    print(summary)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and len(all_hot) == 0 and len(b2b_leads) == 0:
        send_telegram(f"🛠 Тестовый запуск завершен.\n{esc(summary)}")

if __name__ == "__main__":
    main()
