import os
import asyncio
import urllib.request
import urllib.parse
import json
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import AuthKeyDuplicatedError, AuthKeyUnregisteredError

from analyzer import load_history, save_history
from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter
from scout_5_tenders import run_tenders_scout

BOT_TOKEN = (os.environ.get("BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("CHAT_ID") or "").strip()
TG_API_ID = int((os.environ.get("TG_API_ID") or "0").strip() or "0")
TG_API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()


def send_telegram_message(text: str):
    if not BOT_TOKEN or not CHAT_ID or not text.strip():
        return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": text[:4000],
            "disable_web_page_preview": True,
        }
        data = urllib.parse.urlencode(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
    except Exception as e:
        print(f"[Telegram Bot] Ошибка отправки сообщения: {e}")


async def main():
    print("=== Запуск системы поиска клиентов DEKOR-KRD ===")
    seen = load_history()

    tg_leads = []
    b2b_leads = []
    tg_status = "OK"

    if TG_API_ID and TG_API_HASH and TG_SESSION:
        client = TelegramClient(StringSession(TG_SESSION), TG_API_ID, TG_API_HASH)
        try:
            await client.connect()
            if not await client.is_user_authorized():
                tg_status = "Сессия не авторизована"
                print(f"[Telegram] {tg_status}")
            else:
                tg_leads = await run_tg_scout(client, seen)
                b2b_leads = await run_b2b_hunter(client, seen)
        except (AuthKeyDuplicatedError, AuthKeyUnregisteredError) as e:
            tg_status = f"Ошибка сессии: {type(e).__name__}"
            print(f"[Telegram] {tg_status}")
        except Exception as e:
            tg_status = f"Сбой подключения: {e}"
            print(f"[Telegram] {tg_status}")
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
    else:
        tg_status = "Не заданы TG_API_ID/HASH/SESSION"
        print(f"[Telegram] {tg_status}")

    vk_leads = run_vk_scout(seen)
    web_leads = run_web_scout(seen)
    tender_leads = run_tenders_scout(seen)

    save_history(seen)

    all_leads = tg_leads + vk_leads + web_leads + tender_leads
    print("Итог цикла DEKOR-KRD:")
    print(f"• Горячие заявки: {len(all_leads)} (TG: {len(tg_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})")
    print(f"• Новые B2B-контакты (мобильный/TG): {len(b2b_leads)}")

    for lead in all_leads:
        send_telegram_message(lead)

    if b2b_leads:
        b2b_msg = "📇 Новые B2B-контакты DEKOR-KRD:\n\n" + "\n\n".join(b2b_leads[:10])
        send_telegram_message(b2b_msg)

    summary = (
        f"📡 Отчёт радара DEKOR-KRD\n"
        f"• Статус TG: {tg_status}\n"
        f"• Горячие заявки: {len(all_leads)} (TG: {len(tg_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)})\n"
        f"• Новые B2B-контакты: {len(b2b_leads)}"
    )
    send_telegram_message(summary)


if __name__ == "__main__":
    asyncio.run(main())
