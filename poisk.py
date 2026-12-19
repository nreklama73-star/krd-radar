import os
import json
import asyncio
import inspect
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from telethon import TelegramClient
from telethon.sessions import StringSession

from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter

try:
    from scout_5_tenders import run_tender_scout
except Exception:
    def run_tender_scout(seen):
        return []

try:
    from scout_6_max import run_max_scout
except Exception:
    def run_max_scout(seen):
        return []

BOT_TOKEN = (os.environ.get("TG_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("TG_CHAT_ID") or os.environ.get("CHAT_ID") or "").strip()
API_ID = int((os.environ.get("TG_API_ID") or "0").strip() or 0)
API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()

def send_tg_message(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("[Отправка TG] Не заданы TG_BOT_TOKEN или CHAT_ID.")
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
            urllib.request.urlopen(req, timeout=12).read()
        except Exception as e:
            print(f"[Отправка TG] Ошибка отправки: {e}")

async def _call_scout(fn, seen, client):
    params = list(inspect.signature(fn).parameters.keys())
    if params and params[0] == "client":
        res = fn(client, seen)
    else:
        res = fn(seen, client)
    if inspect.isawaitable(res):
        return await res
    return res

async def main():
    print("=== Запуск системы поиска клиентов DEKOR-KRD (TG + MAX + VK + Web + B2B) ===")
    seen = load_history()
    msk_now = datetime.now(timezone(timedelta(hours=3))).strftime("%d.%m %H:%M МСК")

    tg_leads, b2b_contacts = [], []
    if API_ID and API_HASH and TG_SESSION:
        client = TelegramClient(StringSession(TG_SESSION), API_ID, API_HASH)
        try:
            await client.connect()
            if await client.is_user_authorized():
                tg_leads = await _call_scout(run_tg_scout, seen, client)
                b2b_contacts = await _call_scout(run_b2b_hunter, seen, client)
            else:
                print("[TG] Сессия не авторизована.")
        except Exception as e:
            print(f"[TG] Ошибка клиента: {e}")
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass

    max_leads = run_max_scout(seen)
    vk_raw = run_vk_scout(seen)
    vk_leads = []
    for item in vk_raw:
        if isinstance(item, tuple):
            vk_leads.append(f"{item[0]}\n🔗 {item[1]}\n\n{item[2]}")
        else:
            vk_leads.append(str(item))

    web_leads = run_web_scout(seen)
    tender_leads = run_tender_scout(seen)

    all_hot = tg_leads + max_leads + vk_leads + web_leads + tender_leads

    for lead in all_hot:
        send_tg_message(f"🎯 НОВАЯ ЗАЯВКА DEKOR-KRD ({msk_now})\n\n{lead}")

    if b2b_contacts:
        b2b_msg = f"📇 ЦЕЛЕВЫЕ B2B-КОНТАКТЫ КРАСНОДАР ({len(b2b_contacts)}) — {msk_now}\n\n" + "\n\n".join(b2b_contacts[:15])
        send_tg_message(b2b_msg)

    save_history(seen)

    summary = (
        f"Итог цикла DEKOR-KRD:\n"
        f"• Горячие заявки: {len(all_hot)} (TG: {len(tg_leads)}, MAX: {len(max_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})\n"
        f"• Новые B2B-контакты (WhatsApp/TG): {len(b2b_contacts)}"
    )
    print(summary)

    if not all_hot and not b2b_contacts:
        send_tg_message(
            f"📡 Пульс радара DEKOR-KRD ({msk_now})\n"
            f"TG, MAX, ВКонтакте, Веб и B2B-база проверены.\n"
            f"• Горячих заявок за окно: 0\n"
            f"• Новых B2B-контактов: 0"
        )

if __name__ == "__main__":
    asyncio.run(main())
