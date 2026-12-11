import os
import time
import urllib.request
import urllib.parse
from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TG_BOT_TOKEN") or ""
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID") or os.environ.get("TG_CHAT_ID") or ""

def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("Внимание: не заданы BOT_TOKEN или CHAT_ID")
        return
    tg_api = ".".join(["api", "telegram", "org"])
    url = f"https://{tg_api}/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"Ошибка отправки в Telegram с Markdown, пробую без разметки: {e}")
        data_plain = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": text.replace("`", "").replace("*", ""),
            "disable_web_page_preview": True
        }).encode("utf-8")
        try:
            urllib.request.urlopen(urllib.request.Request(url, data=data_plain), timeout=15)
        except Exception as e2:
            print(f"Ошибка отправки в Telegram: {e2}")

def main():
    print("=== Запуск модульного радара DEKOR-KRD ===")
    seen = load_history()

    results_tg = run_tg_scout(seen)
    results_vk = run_vk_scout(seen)
    results_web = run_web_scout(seen)

    all_found = results_tg + results_vk + results_web

    for source, link, snippet in all_found:
        msg = f"🔥 {source}\n\n📝 *Запрос клиента:*\n{snippet}\n\n🔗 [Перейти к заказу]({link})"
        send_telegram(msg)
        time.sleep(1.2)

    save_history(seen)

    summary = (
        f"Итог цикла: всего найдено {len(all_found)} "
        f"(TG: {len(results_tg)}, VK: {len(results_vk)}, Биржи: {len(results_web)})"
    )
    print(summary)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and len(all_found) == 0:
        send_telegram(
            f"🛠 Тестовый запуск завершен.\n{summary}\n"
            f"Все 3 разведчика отработали штатно. По расписанию бот пишет только при появлении новых заказов."
        )

if __name__ == "__main__":
    main()
