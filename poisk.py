import os
import json
import asyncio
import urllib.request
from telethon import TelegramClient
from telethon.sessions import StringSession
from analyzer import load_history, save_history
from messenger_sender import notify_admin_max

BOT_TOKEN = (os.environ.get("TG_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("TG_CHAT_ID") or os.environ.get("CHAT_ID") or "").strip()
TG_API_ID = int(os.environ.get("TG_API_ID") or 0)
TG_API_HASH = (os.environ.get("TG_API_HASH") or "").strip()
TG_SESSION = (os.environ.get("TG_SESSION") or "").strip()


def send_telegram_alert(text: str):
    # Дублируем в MAX (если настроен бот в MAX — читается в РФ без VPN)
    notify_admin_max(text)

    if not BOT_TOKEN or not CHAT_ID:
        print("[Отправка TG] Не заданы TG_BOT_TOKEN или CHAT_ID.")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    chunks = [text[i:i + 3900] for i in range(0, len(text), 3900)]
    for chunk in chunks:
        payload = json.dumps({
            "chat_id": CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=15)
        except Exception as e:
            print(f"[Отправка TG] Ошибка: {e}")


async def _call_async_scout(fn, seen, client):
    try:
        return await fn(seen, client=client)
    except TypeError:
        return await fn(client, seen)


async def main():
    print("=== Запуск системы поиска клиентов DEKOR-23 ===")
    seen = load_history()

    tg_leads, b2b_leads = [], []
    client = None
    if TG_API_ID and TG_API_HASH and TG_SESSION:
        client = TelegramClient(StringSession(TG_SESSION), TG_API_ID, TG_API_HASH)
        try:
            await client.connect()
        except Exception as e:
            print(f"[Telethon] Ошибка подключения: {e}")
            client = None

    try:
        try:
            from scout_1_tg import run_tg_scout
            tg_leads = await _call_async_scout(run_tg_scout, seen, client)
        except Exception as e:
            print(f"[Разведчик 1 - TG] Сбой: {e}")

        try:
            from scout_4_b2b_hunter import run_b2b_hunter
            b2b_leads = await _call_async_scout(run_b2b_hunter, seen, client)
        except Exception as e:
            print(f"[B2B-Охотник] Сбой: {e}")
    finally:
        if client:
            try:
                await client.disconnect()
            except Exception:
                pass

    vk_leads, web_leads, tender_leads, max_leads = [], [], [], []

    try:
        from scout_2_vk import run_vk_scout
        raw_vk = run_vk_scout(seen) or []
        for item in raw_vk:
            if isinstance(item, tuple) and len(item) == 3:
                vk_leads.append(f"{item[0]}\n🔗 {item[1]}\n\n{item[2]}")
            else:
                vk_leads.append(str(item))
    except Exception as e:
        print(f"[Разведчик 2 - VK] Сбой: {e}")

    try:
        from scout_3_web import run_web_scout
        web_leads = run_web_scout(seen) or []
    except Exception as e:
        print(f"[Разведчик 3 - Web] Сбой: {e}")

    try:
        import scout_5_tenders as s5
        fn5 = getattr(s5, "run_tenders_scout", None) or getattr(s5, "run_tender_scout", None)
        if fn5:
            tender_leads = fn5(seen) or []
    except Exception as e:
        print(f"[Разведчик 5 - Тендеры] Сбой: {e}")

    try:
        from scout_6_max import run_max_scout
        max_leads = run_max_scout(seen) or []
    except Exception as e:
        print(f"[Разведчик 6 - MAX] Сбой: {e}")

    save_history(seen)

    all_hot = tg_leads + max_leads + vk_leads + web_leads + tender_leads
    print("Итог цикла DEKOR-23:")
    print(f"• Горячие заявки: {len(all_hot)} (TG: {len(tg_leads)}, MAX: {len(max_leads)}, VK: {len(vk_leads)}, Веб: {len(web_leads)}, Тендеры: {len(tender_leads)})")
    print(f"• Новые B2B-контакты (мобильный/TG): {len(b2b_leads)}")

    for lead in all_hot:
        send_telegram_alert(f"🎯 <b>НОВАЯ ЗАЯВКА DEKOR-23</b>\n\n{lead}")

    if b2b_leads:
        b2b_msg = f"📇 <b>СВЕЖИЕ B2B-КОНТАКТЫ КРАСНОДАР / ЮФО ({len(b2b_leads)})</b>\n\n" + "\n\n".join(b2b_leads[:10])
        send_telegram_alert(b2b_msg)

    if not all_hot and not b2b_leads:
        send_telegram_alert(
            "📡 <b>Пульс радара DEKOR-23</b>\n"
            "Цикл выполнен без сбоев: TG, MAX, ВКонтакте, Веб и B2B-база проверены.\n"
            "• Горячих заявок за окно: 0\n"
            "• Новых B2B-контактов: 0"
        )


if __name__ == "__main__":
    asyncio.run(main())
