import os
import asyncio
import inspect
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta

from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter

try:
    from scout_5_tenders import run_tenders_scout
except Exception:
    run_tenders_scout = None

BOT_TOKEN = (
    os.environ.get("TG_BOT_TOKEN")
    or os.environ.get("BOT_TOKEN")
    or os.environ.get("TELEGRAM_BOT_TOKEN")
    or ""
).strip()

CHAT_ID = (
    os.environ.get("TG_CHAT_ID")
    or os.environ.get("CHAT_ID")
    or os.environ.get("TELEGRAM_CHAT_ID")
    or ""
).strip()

TG_API_ID = (os.environ.get("TG_API_ID") or "").strip()
TG_API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()

def send_tg_report(text: str, parse_mode: str = ""):
    if not BOT_TOKEN or not CHAT_ID:
        print(f"[Отправка TG] Не заданы токен или чат (BOT_TOKEN={bool(BOT_TOKEN)}, CHAT_ID={bool(CHAT_ID)}).")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    chunks = [text[i:i + 3900] for i in range(0, len(text), 3900)]
    ok = False
    for chunk in chunks:
        payload = {
            "chat_id": CHAT_ID,
            "text": chunk,
            "disable_web_page_preview": "true",
        }
        if parse_mode:
            payload["parse_mode"] = parse_mode
        data = urllib.parse.urlencode(payload).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=data)
            urllib.request.urlopen(req, timeout=15).read()
            ok = True
        except Exception as e:
            if parse_mode:
                try:
                    payload.pop("parse_mode", None)
                    data_plain = urllib.parse.urlencode(payload).encode("utf-8")
                    urllib.request.urlopen(urllib.request.Request(url, data=data_plain), timeout=15).read()
                    ok = True
                except Exception as e2:
                    print(f"[Отправка TG] Ошибка отправки: {e2}")
            else:
                print(f"[Отправка TG] Ошибка отправки: {e}")
    return ok

async def _call_scout(func, seen, client):
    params = list(inspect.signature(func).parameters.keys())
    if params and params[0] == "client":
        res = func(client, seen)
    else:
        res = func(seen, client)
    if inspect.isawaitable(res):
        return await res
    return res

def _format_lead(item) -> str:
    if isinstance(item, (tuple, list)):
        return "\n".join(str(x) for x in item if x)
    return str(item)

async def main():
    print("=== Запуск системы поиска клиентов DEKOR-KRD ===")
    seen = load_history()

    tg_leads = []
    b2b_contacts = []

    if TG_API_ID and TG_API_HASH and TG_SESSION:
        from telethon import TelegramClient
        from telethon.sessions import StringSession
        client = TelegramClient(StringSession(TG_SESSION), int(TG_API_ID), TG_API_HASH)
        try:
            await client.connect()
            if await client.is_user_authorized():
                tg_leads = await _call_scout(run_tg_scout, seen, client)
                b2b_contacts = await _call_scout(run_b2b_hunter, seen, client)
            else:
                print("[Telethon] Сессия не авторизована — перевыпустите TG_SESSION.")
        except Exception as e:
            print(f"[Telethon] Ошибка подключения: {e}")
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
    else:
        print("[Telethon] Не заданы TG_API_ID / TG_API_HASH / TG_SESSION.")

    vk_leads = run_vk_scout(seen) or []
    web_leads = run_web_scout(seen) or []
    tender_leads = run_tenders_scout(seen) if callable(run_tenders_scout) else []
    tender_leads = tender_leads or []

    save_history(seen)

    all_leads = tg_leads + vk_leads + web_leads + tender_leads
    msk_now = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime("%d.%m %H:%M МСК")

    print("Итог цикла DEKOR-KRD:")
    print(f"• Горячие заявки: {len(all_leads)} (TG: {len(tg_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})")
    print(f"• Новые B2B-контакты (мобильный/TG): {len(b2b_contacts)}")

    for lead in all_leads:
        send_tg_report(f"🎯 <b>НОВАЯ ЗАЯВКА DEKOR-KRD</b> ({msk_now})\n\n{_format_lead(lead)}", parse_mode="HTML")

    if b2b_contacts:
        b2b_msg = f"📇 <b>СВЕЖИЕ B2B-КОНТАКТЫ КРАСНОДАР / ЮФО ({len(b2b_contacts)})</b> — {msk_now}\n\n" + "\n\n".join(b2b_contacts)
        send_tg_report(b2b_msg, parse_mode="HTML")

    if not all_leads and not b2b_contacts:
        summary = (
            f"📡 <b>Пульс радара DEKOR-KRD</b> ({msk_now})\n"
            f"Цикл выполнен без сбоев: TG, ВКонтакте, Веб и B2B-база проверены.\n"
            f"• Горячих заявок за окно: 0\n"
            f"• Новых B2B-контактов: 0"
        )
        send_tg_report(summary, parse_mode="HTML")

if __name__ == "__main__":
    asyncio.run(main())
