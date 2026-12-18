import os
import asyncio
import urllib.request
import urllib.parse
import json

from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import AuthKeyDuplicatedError

from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter
from scout_5_tenders import run_tender_scout

BOT_TOKEN = (os.environ.get("BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("CHAT_ID") or "").strip()
TG_API_ID = int(os.environ.get("TG_API_ID") or 0)
TG_API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()

def send_tg_report(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("[Бот] BOT_TOKEN или CHAT_ID не заданы.")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    chunks = [text[i:i+3900] for i in range(0, len(text), 3900)]
    for ch in chunks:
        data = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": ch,
            "disable_web_page_preview": "true"
        }).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=data)
            with urllib.request.urlopen(req, timeout=15) as resp:
                resp.read()
        except Exception as e:
            print(f"[Бот] Ошибка отправки сообщения: {e}")

async def main():
    print("=== Запуск системы поиска клиентов DEKOR-KRD ===")
    seen = load_history()

    tg_client = None
    if TG_API_ID and TG_API_HASH and TG_SESSION:
        try:
            tg_client = TelegramClient(
                StringSession(TG_SESSION),
                TG_API_ID,
                TG_API_HASH,
                connection_retries=2,
                retry_delay=2
            )
            await tg_client.connect()
            if not await tg_client.is_user_authorized():
                print("[TG-Клиент] Сессия не авторизована. Обновите TG_SESSION.")
                await tg_client.disconnect()
                tg_client = None
        except AuthKeyDuplicatedError:
            print("[TG-Клиент] КРИТИЧНО: AuthKeyDuplicatedError — ключ сессии использован с двух IP. Перевыпустите TG_SESSION.")
            tg_client = None
        except Exception as e:
            print(f"[TG-Клиент] Ошибка подключения: {e}")
            tg_client = None

    try:
        tg_leads = await run_tg_scout(seen, client=tg_client)
        vk_leads = run_vk_scout(seen)
        web_leads = run_web_scout(seen)
        tender_leads = run_tender_scout(seen)
        b2b_contacts = await run_b2b_hunter(seen, client=tg_client)
    finally:
        if tg_client:
            try:
                await tg_client.disconnect()
            except Exception:
                pass

    save_history(seen)

    all_leads = tg_leads + vk_leads + web_leads + tender_leads
    print(f"Итог цикла DEKOR-KRD:\n• Горячие заявки: {len(all_leads)} (TG: {len(tg_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})\n• Новые B2B-контакты (мобильный/TG): {len(b2b_contacts)}")

    for lead in all_leads:
        send_tg_report(lead)

    if b2b_contacts:
        msg = "🎯 Новые живые B2B-контакты (Краснодар / ЮФО):\n\n" + "\n\n".join(b2b_contacts[:15])
        send_tg_report(msg)

if __name__ == "__main__":
    asyncio.run(main())
