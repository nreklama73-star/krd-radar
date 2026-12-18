import os
import asyncio
import urllib.request
import urllib.parse
import json
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import AuthKeyDuplicatedError

from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter
from scout_5_tenders import run_tender_scout
from analyzer import is_relevant_lead, get_ai_stats

TG_API_ID = os.environ.get("TG_API_ID")
TG_API_HASH = os.environ.get("TG_API_HASH")
TG_SESSION = os.environ.get("TG_SESSION")
BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID")
VK_TOKEN = os.environ.get("VK_TOKEN")

HISTORY_FILE = "history.txt"
REPLIED_FILE = "replied_users.txt"


def load_lines(filepath):
    if not os.path.exists(filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            pass
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def save_lines(filepath, items):
    lines = sorted(list(items))[-15000:]
    with open(filepath, "w", encoding="utf-8") as f:
        for item in lines:
            f.write(item + "\n")


def send_telegram_alert(text):
    if not BOT_TOKEN or not ADMIN_CHAT_ID:
        print("Внимание: не заданы BOT_TOKEN или ADMIN_CHAT_ID.")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": ADMIN_CHAT_ID,
        "text": text,
        "disable_web_page_preview": "true"
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(req, timeout=15) as response:
            res = json.loads(response.read().decode("utf-8"))
            if not res.get("ok"):
                print(f"Ошибка Telegram API: {res}")
    except Exception as e:
        print(f"Ошибка отправки уведомления в бот: {e}")


async def create_shared_tg_client():
    if not TG_API_ID or not TG_API_HASH or not TG_SESSION:
        print("[Telegram] Не заданы TG_API_ID / TG_API_HASH / TG_SESSION.")
        return None

    client = TelegramClient(
        StringSession(TG_SESSION.strip()),
        int(TG_API_ID),
        TG_API_HASH,
        connection_retries=2,
        retry_delay=2,
        timeout=15,
    )
    try:
        await client.connect()
        if not await client.is_user_authorized():
            print("[Telegram] Сессия не авторизована. Обновите секрет TG_SESSION.")
            await client.disconnect()
            return None
        return client
    except AuthKeyDuplicatedError:
        print("[Telegram] КРИТИЧНО: Ключ сессии TG_SESSION аннулирован (AuthKeyDuplicatedError). Перевыпустите TG_SESSION и обновите секрет в GitHub!")
        try:
            await client.disconnect()
        except Exception:
            pass
        return None
    except Exception as e:
        print(f"[Telegram] Ошибка подключения: {e}")
        try:
            await client.disconnect()
        except Exception:
            pass
        return None


async def main():
    print("=== Запуск системы поиска клиентов DEKOR-KRD ===")
    seen = load_lines(HISTORY_FILE)
    replied_users = load_lines(REPLIED_FILE)

    tg_leads = []
    b2b_count = 0

    tg_client = await create_shared_tg_client()
    try:
        if tg_client:
            tg_leads = await run_tg_scout(
                tg_client,
                seen,
                replied_users,
                notify_callback=send_telegram_alert
            )
        else:
            print("[Разведчик 1 - TG] Пропущен (нет активной сессии Telegram).")

        vk_leads = run_vk_scout(VK_TOKEN, seen)
        web_leads = run_web_scout(seen)
        tender_leads = run_tender_scout(seen)

        all_leads = tg_leads + vk_leads + web_leads + tender_leads

        for category, link, text in all_leads:
            if not category.startswith("⚡") and not category.startswith("🍽"):
                if not is_relevant_lead(text, source_name=category):
                    continue

            alert_msg = (
                f"{category}\n\n"
                f"📝 Текст запроса:\n{text}\n\n"
                f"🔗 Ссылка для ответа: {link}"
            )
            send_telegram_alert(alert_msg)
            await asyncio.sleep(0.5)

        if tg_client and tg_client.is_connected():
            b2b_count = await run_b2b_hunter(
                tg_client,
                notify_callback=send_telegram_alert
            )
        else:
            print("[B2B-Охотник] Пропущен (нет активной сессии Telegram).")

    finally:
        if tg_client:
            try:
                await tg_client.disconnect()
            except Exception:
                pass

    save_lines(HISTORY_FILE, seen)
    save_lines(REPLIED_FILE, replied_users)
    print(
        f"Итог цикла DEKOR-KRD:\n"
        f"• Горячие заявки: {len(all_leads)} "
        f"(TG: {len(tg_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})\n"
        f"• Новые B2B-контакты (мобильный/TG): {b2b_count}"
    )
    print(get_ai_stats())


if __name__ == "__main__":
    asyncio.run(main())
