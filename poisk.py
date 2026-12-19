import os
import time
import asyncio
import datetime
import urllib.request
import urllib.parse
import json

from telethon import TelegramClient
from telethon.sessions import StringSession
from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter
from scout_5_tenders import run_tender_scout
from scout_6_max import run_max_scout

BOT_TOKEN = (os.environ.get("TG_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("TG_CHAT_ID") or os.environ.get("CHAT_ID") or "").strip()
TG_API_ID = (os.environ.get("TG_API_ID") or "").strip()
TG_API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()

def send_tg_message(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("[Отправка TG] Не заданы TG_BOT_TOKEN или CHAT_ID.")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    chunks = [text[i:i+3900] for i in range(0, len(text), 3900)]
    for ch in chunks:
        payload = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": ch,
            "parse_mode": "HTML",
            "disable_web_page_preview": "true"
        }).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=payload)
            urllib.request.urlopen(req, timeout=12)
            time.sleep(0.3)
        except Exception as e:
            print(f"[Отправка TG] Ошибка: {e}")

async def main():
    print("=== Запуск системы поиска клиентов DEKOR-23 ===")
    seen = load_history()
    msk_now = (datetime.datetime.utcnow() + datetime.timedelta(hours=3)).strftime("%d.%m %H:%M МСК")

    client = None
    if TG_API_ID and TG_API_HASH and TG_SESSION:
        try:
            client = TelegramClient(StringSession(TG_SESSION), int(TG_API_ID), TG_API_HASH)
            await client.connect()
        except Exception as e:
            print(f"[Telethon] Ошибка подключения: {e}")
            client = None

    tg_leads = await run_tg_scout(seen, client)
    b2b_contacts = await run_b2b_hunter(seen, client)

    if client:
        try:
            await client.disconnect()
        except Exception:
            pass

    vk_raw = run_vk_scout(seen)
    vk_leads = []
    for item in vk_raw:
        if isinstance(item, tuple) and len(item) >= 3:
            vk_leads.append(f"{item[0]}\n🔗 {item[1]}\n\n{item[2]}")
        else:
            vk_leads.append(str(item))

    web_leads = run_web_scout(seen)
    tender_leads = run_tender_scout(seen)
    max_leads = run_max_scout(seen)

    save_history(seen)

    all_hot = tg_leads + max_leads + vk_leads + web_leads + tender_leads
    print(f"Итог цикла DEKOR-23:\n• Горячие заявки: {len(all_hot)} (TG: {len(tg_leads)}, MAX: {len(max_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})\n• Новые B2B-контакты: {len(b2b_contacts)}")

    for lead in all_hot:
        send_tg_message(f"🎯 <b>НОВАЯ ЗАЯВКА DEKOR-23</b> ({msk_now})\n\n{lead}")

    if b2b_contacts:
        header = f"📇 <b>СВЕЖИЕ B2B-КОНТАКТЫ КРАСНОДАР / ЮФО ({len(b2b_contacts)})</b> — {msk_now}\n\n"
        send_tg_message(header + "\n\n".join(b2b_contacts))

    if not all_hot and not b2b_contacts:
        send_tg_message(
            f"📡 <b>Пульс радара DEKOR-23</b> ({msk_now})\n"
            f"Цикл выполнен: TG, MAX, ВКонтакте, Веб и B2B-база проверены.\n"
            f"• Горячих заявок за окно: 0\n"
            f"• Новых B2B-контактов: 0"
        )

if __name__ == "__main__":
    asyncio.run(main())
