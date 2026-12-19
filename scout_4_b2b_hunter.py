import re
import asyncio
from telethon.errors import AuthKeyDuplicatedError
from analyzer import clean_text

# Ищем ИМЕННО тех, у кого ЕСТЬ ЗАКАЗ / ПОТРЕБНОСТЬ на наши услуги в Краснодаре и крае
B2B_SEARCH_KEYWORDS = [
    "ищу фрезеровку краснодар",
    "нужен раскрой краснодар",
    "фрезеровка композита краснодар",
    "фасадные кассеты краснодар",
    "монтаж вентфасада краснодар",
    "входная группа краснодар",
    "согласование вывески краснодар",
    "дизайнер интерьера краснодар",
    "комплектация объектов краснодар",
    "открытие ресторана краснодар",
    "бренд шеф краснодар",
    "посуда для ресторана"
]

# ЖЁСТКИЙ БАН: любые цеха, производители, мебельные фасады МДФ и самореклама услуг
B2B_PRODUCER_AND_MDF_STOP = [
    "собственное производство", "свой цех", "наше производство", "от производителя",
    "мебельный цех", "мебельная фабрика", "мебель на заказ", "кухни на заказ",
    "шкафы-купе", "фасады мдф", "мебельные фасады", "фасады для мебели",
    "пленка пвх", "эмаль мдф", "раскрой лдсп", "кромление", "присадка",
    "услуги фрезеровки", "выполним раскрой", "принимаем заказы", "изготовим на заказ",
    "станок чпу", "продам", "сдам", "ваканси", "требуется", "ищу работу"
]

# Обязательный признак, что человек — ЗАКАЗЧИК, ДИЗАЙНЕР, МОНТАЖНИК БЕЗ ЦЕХА или РЕСТОРАТОР
B2B_BUYER_SIGNALS = [
    "ищу", "нужен", "нужна", "нужно", "нужны", "подскажите", "кто делает",
    "кто режет", "посоветуйте", "просчитать", "расчет", "расчёт", "тендер", "подрядчик",
    "дизайн-проект", "дизайнер", "архитектор", "комплектац", "дизайн интерьера",
    "монтаж", "объект", "фасад", "входная группа", "реконструкц",
    "ресторан", "кафе", "бар", "шеф-повар", "бренд-шеф", "открытие", "меню"
]

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (только заказчики: стройка/фасады АКП, дизайнеры, HoReCa) ===")
    found_contacts = []
    if client is None:
        print("[B2B-Охотник] Пропуск: нет активного клиента Telethon.")
        return found_contacts

    for kw in B2B_SEARCH_KEYWORDS:
        try:
            async for msg in client.iter_messages(None, search=kw, limit=20):
                if not msg or not msg.message:
                    continue
                text = clean_text(msg.message)
                t_low = text.lower()

                if len(text) < 30 or len(text) > 1500:
                    continue
                if any(stop in t_low for stop in B2B_PRODUCER_AND_MDF_STOP):
                    continue
                if not any(sig in t_low for sig in B2B_BUYER_SIGNALS):
                    continue

                phones = PHONE_RE.findall(text)
                tgs = [u for u in TG_USER_RE.findall(text) if not u.lower().endswith("bot")]

                try:
                    sender = await msg.get_sender()
                    if sender and getattr(sender, "username", None) and not getattr(sender, "bot", False):
                        if sender.username not in tgs:
                            tgs.append(sender.username)
                except Exception:
                    pass

                if not phones and not tgs:
                    continue

                contact_key = f"b2b_{phones[0] if phones else tgs[0]}"
                if contact_key in seen:
                    continue
                seen.add(contact_key)

                chat_title = getattr(msg.chat, "title", "") or getattr(msg.chat, "username", "") or "Telegram"
                p_str = ", ".join(dict.fromkeys(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in dict.fromkeys(tgs)) if tgs else "—"

                found_contacts.append(
                    f"🏢 <b>{chat_title}</b> (запрос: {kw})\n"
                    f"📞 Моб: {p_str} | 💬 TG: {t_str}\n"
                    f"📝 {text[:240]}"
                )
            await asyncio.sleep(0.5)
        except AuthKeyDuplicatedError:
            print("[B2B-Охотник] Ошибка: AuthKeyDuplicatedError.")
            break
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено реальных заказчиков: {len(found_contacts)}")
    return found_contacts
