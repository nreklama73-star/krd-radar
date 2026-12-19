import os
import asyncio
import urllib.request
import urllib.parse
import json

from analyzer import load_history, save_history

try:
    from scout_1_tg import run_tg_scout
except Exception as e:
    print(f"[Инициализация] scout_1_tg недоступен: {e}")
    async def run_tg_scout(seen, client=None): return []

try:
    from scout_2_vk import run_vk_scout
except Exception as e:
    print(f"[Инициализация] scout_2_vk недоступен: {e}")
    def run_vk_scout(seen): return []

try:
    from scout_3_web import run_web_scout
except Exception as e:
    print(f"[Инициализация] scout_3_web недоступен: {e}")
    def run_web_scout(seen): return []

try:
    from scout_4_b2b_hunter import run_b2b_hunter
except Exception as e:
    print(f"[Инициализация] scout_4_b2b_hunter недоступен: {e}")
    async def run_b2b_hunter(seen, client=None): return []

try:
    import scout_5_tenders as _s5
    run_tender_scout = getattr(_s5, "run_tender_scout", getattr(_s5, "run_tenders_scout", getattr(_s5, "run_scout", None)))
    if run_tender_scout is None:
        def run_tender_scout(seen): return []
except Exception as e:
    print(f"[Инициализация] scout_5_tenders недоступен: {e}")
    def run_tender_scout(seen): return []

try:
    from scout_6_max import run_max_scout
except Exception as e:
    print(f"[Инициализация] scout_6_max недоступен: {e}")
    def run_max_scout(seen): return []

BOT_TOKEN = (os.environ.get("TG_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("CHAT_ID") or os.environ.get("TG_CHAT_ID") or "").strip()
TG_API_ID = (os.environ.get("TG_API_ID") or "").strip()
TG_API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()

def send_tg_message(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("[Отправка TG] Не заданы TG_BOT_TOKEN или CHAT_ID.")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    chunks = [text[i:i+3900] for i in range(0, len(text), 3900)]
    for chunk in chunks:
        data = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": "true"
        }).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=data)
            urllib.request.urlopen(req, timeout=15)
        except Exception as e:
            print(f"[Отправка TG] Ошибка отправки: {e}")

async def main():
    print("=== Запуск системы поиска клиентов DEKOR-23 ===")
    seen = load_history()

    tg_leads = []
    b2b_contacts = []

    client = None
    if TG_API_ID and TG_API_HASH and TG_SESSION:
        try:
            from telethon import TelegramClient
            from telethon.sessions import StringSession
            client = TelegramClient(StringSession(TG_SESSION), int(TG_API_ID), TG_API_HASH)
            await client.connect()
            if not await client.is_user_authorized():
                print("[Telethon] Сессия не авторизована.")
                client = None
        except Exception as e:
            print(f"[Telethon] Ошибка подключения: {e}")
            client = None

    try:
        if client:
            tg_leads = await run_tg_scout(seen, client)
            b2b_contacts = await run_b2b_hunter(seen, client)
        else:
            print("[Telethon] Пропуск TG-разведчиков (нет активного клиента).")
    finally:
        if client:
            try:
                await client.disconnect()
            except Exception:
                pass

    vk_leads = []
    try:
        raw_vk = run_vk_scout(seen)
        for item in raw_vk:
            if isinstance(item, tuple):
                vk_leads.append(f"{item[0]}\n🔗 {item[1]}\n\n{item[2]}")
            else:
                vk_leads.append(str(item))
    except Exception as e:
        print(f"[Разведчик 2 - VK] Ошибка: {e}")

    web_leads = []
    try:
        web_leads = run_web_scout(seen)
    except Exception as e:
        print(f"[Разведчик 3 - Web/RSS] Ошибка: {e}")

    tender_leads = []
    try:
        tender_leads = run_tender_scout(seen)
    except Exception as e:
        print(f"[Разведчик 5 - Тендеры] Ошибка: {e}")

    max_leads = []
    try:
        max_leads = run_max_scout(seen)
    except Exception as e:
        print(f"[Разведчик 6 - MAX] Ошибка: {e}")

    save_history(seen)

    all_leads = tg_leads + max_leads + vk_leads + web_leads + tender_leads
    print(f"Итог цикла DEKOR-23:")
    print(f"• Горячие заявки: {len(all_leads)} (TG: {len(tg_leads)}, MAX: {len(max_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})")
    print(f"• Новые B2B-контакты (WA / MAX / TG): {len(b2b_contacts)}")

    for lead in all_leads:
        send_tg_message(f"🎯 <b>НОВАЯ ЗАЯВКА DEKOR-23</b>\n\n{lead}")

    if b2b_contacts:
        header = f"📇 <b>СВЕЖИЕ B2B-КОНТАКТЫ КРАСНОДАР / ЮФО ({len(b2b_contacts)})</b>\n\n"
        send_tg_message(header + "\n\n".join(b2b_contacts))

if __name__ == "__main__":
    asyncio.run(main())
