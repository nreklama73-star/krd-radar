import os
import time
import urllib.request
import urllib.parse
from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TG_BOT_TOKEN") or ""
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID") or os.environ.get("TG_CHAT_ID") or ""

def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("Внимание: не заданы BOT_TOKEN или CHAT_ID")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }).encode("utf-8")
    try:
        urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15)
    except Exception as e:
        print(f"Ошибка Markdown ({e}), отправляю обычным текстом")
        data_plain = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": text.replace("*", "").replace("`", ""),
            "disable_web_page_preview": True
        }).encode("utf-8")
        try:
            urllib.request.urlopen(urllib.request.Request(url, data=data_plain), timeout=15)
        except Exception as e2:
            print(f"Ошибка отправки в Telegram: {e2}")

def format_b2b_card(lead):
    c = lead["contacts"]
    pitch_encoded = urllib.parse.quote(lead["pitch"])
    lines = [
        f"🎯 *НОВЫЙ ПОТЕНЦИАЛЬНЫЙ КЛИЕНТ (B2B)*",
        f"🏢 *Компания:* {lead['title']}",
        f"📌 *Ниша:* {lead['niche']}",
        f"🌐 *Сайт:* {lead['url']}",
        ""
    ]
    if c["phones"]:
        lines.append("📞 *Телефон:* " + ", ".join(f"+{p}" for p in c["phones"]))
    if c["wa"]:
        wa_num = c["wa"][0]
        lines.append(f"💬 *WhatsApp (1 клик с текстом):* https://wa.me/{wa_num}?text={pitch_encoded}")
    elif c["phones"]:
        wa_num = c["phones"][0]
        lines.append(f"💬 *WhatsApp (по номеру):* https://wa.me/{wa_num}?text={pitch_encoded}")
    if c["tg"]:
        tg_user = c["tg"][0]
        lines.append(f"✈️ *Telegram:* https://t.me/{tg_user}")
    if c["emails"]:
        lines.append("✉️ *Email:* " + ", ".join(c["emails"]))

    lines.extend([
        "",
        "📝 *Готовое КП для отправки (нажмите чтобы скопировать):*",
        f"`{lead['pitch']}`"
    ])
    return "\n".join(lines)

def main():
    print("=== Запуск системы поиска и продаж DEKOR-KRD ===")
    seen = load_history()

    # 1. Горячие входящие запросы из Telegram и форумов
    results_tg = run_tg_scout(seen)
    results_web = run_web_scout(seen)
    all_hot = results_tg + results_web

    for source, link, snippet in all_hot:
        msg = f"🔥 *ГОРЯЧИЙ ЗАПРОС*\n{source}\n\n📝 *Текст:*\n{snippet}\n\n🔗 [Открыть источник]({link})"
        send_telegram(msg)
        time.sleep(1.2)

    # 2. Активный B2B-охотник за потребителями услуг в Краснодаре
    b2b_leads = run_b2b_hunter(seen)
    for lead in b2b_leads:
        card = format_b2b_card(lead)
        send_telegram(card)
        time.sleep(1.5)

    save_history(seen)

    summary = (
        f"Итог цикла DEKOR-KRD:\n"
        f"• Горячие запросы: {len(all_hot)} (TG: {len(results_tg)}, Форумы: {len(results_web)})\n"
        f"• Найдено новых B2B-клиентов с КП: {len(b2b_leads)}"
    )
    print(summary)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and len(all_hot) == 0 and len(b2b_leads) == 0:
        send_telegram(f"🛠 Тестовый запуск завершен.\n{summary}")

if __name__ == "__main__":
    main()
