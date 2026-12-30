import re
import time
import random
import asyncio
import urllib.parse
from datetime import datetime, timezone, timedelta
from telethon.tl.functions.contacts import SearchRequest
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.errors import AuthKeyDuplicatedError, FloodWaitError
from analyzer import clean_text, get_text_fingerprint, select_portfolio_photos

MAX_AGE_DAYS = 14
MAX_B2B_AUTO_REPLIES = 2
MAX_RUNTIME_SEC = 85

GLOBAL_ARCH_QUERIES = [
    "архитектурное бюро",
    "проектное бюро архитектура",
    "студия архитектуры москва",
    "архитектурная мастерская",
    "фасадное проектирование",
    "фасадные решения вентфасад",
    "коммерческая архитектура",
    "архитекторы краснодар",
    "архитектурное бюро сочи",
    "девелопмент архитектура"
]

LPR_MARKERS = (
    "архитектурное бюро", "архитектурная мастерская", "архитектурная студия",
    "студия архитектуры", "проектное бюро", "проектная организация",
    "главный архитектор", "гап", "гип", "руководитель студии", "основатель бюро",
    "фасадное проектирование", "фасадная компания", "фасадные системы",
    "вентфасад", "нвф", "девелопер", "застройщик", "генподрядчик",
    "коммерческая недвижимость", "реконструкция зданий", "проектирование зданий"
)

JUNK_AND_FREELANCE_STOP = (
    "визуализатор", "3d визуализац", "3d-визуализац", "рендер", "чертежник", "чертёжник",
    "студент", "подработк", "ищу работу", "резюме", "ваканси", "требуются",
    "обмер", "замерщик", "мебель на заказ", "шкафы-купе", "кухни на заказ",
    "раскрой лдсп", "фасады мдф", "шторы", "жалюзи", "умный дом", "автоматизац",
    "роспись стен", "декор стен", "таргет", "яндекс директ", "продвижение дизайнер",
    "курс по", "вебинар", "школа дизайна", "обучение", "маркетплейс", "китай",
    "продажа квартир", "ипотека", "сдам ", "сниму ", "новости", "казино", "крипт"
)

BLOCKED_TG_USERS = {
    "krd_tipich", "chp_krd", "krd_tipich_bot", "chpkrasnodar_bot",
    "stroyka_krd_bot", "kuban_krd", "che_anatoly", "tg_analytics_bot"
}

PHONE_RE = re.compile(r'(?:\+7|8)[\s\-\(]?9\d{2}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}')
TG_USER_RE = re.compile(r'@([a-zA-Z0-9_]{5,32})')

WEEKLY_KP_VARIANTS = [
    (
        "Здравствуйте! Меня зовут Армен, производственно-инженерное бюро DEKOR-23 (Краснодар, работаем по всей России).\n\n"
        "Мы специализируемся на сложных объемных 3D-фасадах и входных группах из АКП (в т.ч. со скрытой LED-подсветкой). "
        "Наше главное отличие — мы не просто режем металл по чужим чертежам, а сами проектируем геометрию фасадов и разрабатываем технологию их устройства: от 3D-модели и разверток до узлов крепления. От архитектора нужен только эскиз и интерес.\n\n"
        "Хотим посоветоваться с вами как с практикующими специалистами: насколько такие параметрические фасады актуальны для ваших проектов и каких инженерных решений вам обычно не хватает от подрядчиков? Прикрепляю фото наших 3D-кассет.\n"
        "Тел. / WhatsApp / TG: +7 927 117-92-01"
    ),
    (
        "Добрый день! Пишу вам из производственно-инженерного бюро DEKOR-23 (Краснодар, поставки и монтаж по всей РФ).\n\n"
        "Мы создаем нестандартные параметрические 3D-фасады из композита с контурной подсветкой. Всю инженерную часть берем на себя: сами проектируем конструктив, разрабатываем технологию сборки, узлы примыкания и производим кассеты на ЧПУ (стол 2000×4000 мм).\n\n"
        "Сейчас формируем программу на новый сезон и собираем обратную связь от архитектурного сообщества: интересны ли вам подобные объемные решения в коммерческих или жилых проектах? Будем признательны за ваше мнение! Фото работ прикладываю.\n"
        "С уважением, Армен | +7 927 117-92-01"
    ),
    (
        "Здравствуйте! Я Армен, руководитель инженерно-производственного бюро DEKOR-23 (Краснодар, работаем со студиями по всей России).\n\n"
        "Часто архитекторы отказываются от сложных 3D-фасадов из АКП, потому что цеха не умеют их считать и конструировать. Мы закрываем этот вопрос под ключ: сами проектируем 3D-геометрию, разрабатываем технологию устройства фасада и выпускаем готовые кассеты с подсветкой.\n\n"
        "Подскажите, пожалуйста, с профессиональной точки зрения — насколько востребована сейчас сложная пластика фасадов у ваших заказчиков и стоит ли нам углубляться в разработку типовых параметрических серий? Прикрепляю примеры наших кассет.\n"
        "Тел. / WhatsApp: +7 927 117-92-01"
    ),
    (
        "Добрый день! Производственно-инженерное бюро DEKOR-23 (Краснодар, работаем по всей России).\n\n"
        "Разрабатываем и производим сложные объемные 3D-фасады из АКП с LED-подсветкой. От вас — архитектурная идея или концепт, от нас — полный инжиниринг, разработка технологии крепления, развертки и изготовление кассет.\n\n"
        "Будем рады узнать ваше экспертное мнение: актуальны ли такие фасадные системы в ваших текущих задачах и какие узлы вызывают больше всего вопросов при реализации? Фото выполненных 3D-кассет во вложении.\n"
        "С уважением, Армен | +7 927 117-92-01"
    )
]


def _get_current_weekly_kp() -> str:
    week_num = datetime.now(timezone.utc).isocalendar()[1]
    return WEEKLY_KP_VARIANTS[week_num % len(WEEKLY_KP_VARIANTS)]


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r'\D', '', raw)
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    return digits


def _extract_contacts(text: str) -> tuple:
    phones = PHONE_RE.findall(text or "")
    raw_tgs = [
        u for u in TG_USER_RE.findall(text or "")
        if u.lower() not in ("gmail", "mail", "yandex", "bk", "list", "inbox")
        and u.lower() not in BLOCKED_TG_USERS
        and not u.lower().endswith("bot")
    ]
    norm_phones = list(dict.fromkeys(_normalize_phone(p) for p in phones if len(_normalize_phone(p)) == 11))
    norm_tgs = list(dict.fromkeys(u for u in raw_tgs))
    return phones, norm_phones, norm_tgs


def _is_lpr_profile(text: str) -> bool:
    t = (text or "").lower()
    if any(sw in t for sw in JUNK_AND_FREELANCE_STOP):
        return False
    return any(m in t for m in LPR_MARKERS)


async def _send_kp_with_photos(client, target, text: str, context_text: str):
    photos = select_portfolio_photos(f"фасадные кассеты 3d акп {context_text}")
    if photos:
        try:
            await client.send_file(target, photos, caption=text[:1024])
            if len(text) > 1024:
                await asyncio.sleep(1.0)
                await client.send_message(target, text[1024:])
            return True
        except Exception:
            pass
    await client.send_message(target, text)
    return False


async def _discover_global_chats(client) -> list:
    discovered = []
    seen_ids = set()
    sample_queries = random.sample(GLOBAL_ARCH_QUERIES, min(4, len(GLOBAL_ARCH_QUERIES)))
    for q in sample_queries:
        try:
            res = await asyncio.wait_for(client(SearchRequest(q=q, limit=8)), timeout=8.0)
            for chat in getattr(res, "chats", []):
                cid = getattr(chat, "id", None)
                uname = getattr(chat, "username", None)
                if cid and uname and cid not in seen_ids:
                    seen_ids.add(cid)
                    discovered.append(chat)
            await asyncio.sleep(0.5)
        except FloodWaitError as fw:
            await asyncio.sleep(min(fw.seconds, 10))
        except Exception:
            continue
    return discovered


async def run_b2b_hunter(seen: set, client=None) -> list:
    print("=== Запуск B2B-Охотника (Архитектурные бюро и фасадные компании РФ) ===")
    found_contacts = []
    if client is None:
        return found_contacts

    start_ts = time.monotonic()
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    auto_sent_count = 0
    current_kp = _get_current_weekly_kp()

    chats = await _discover_global_chats(client)
    random.shuffle(chats)
    print(f"[B2B-Охотник] Найдено площадок в поиске: {len(chats)}")

    for chat in chats[:10]:
        if time.monotonic() - start_ts > MAX_RUNTIME_SEC:
            print("[B2B-Охотник] Достигнут лимит времени (85с) — сохраняем собранные контакты.")
            break

        chat_title = getattr(chat, "title", "Архитектурное бюро")
        chat_uname = getattr(chat, "username", "") or ""
        about_text = ""

        try:
            full = await asyncio.wait_for(client(GetFullChannelRequest(chat)), timeout=5.0)
            about_text = getattr(full.full_chat, "about", "") or ""
        except Exception:
            about_text = ""

        # 1. Проверяем описание самого канала/бюро (шапка профиля)
        header_combined = f"{chat_title} {about_text}"
        if _is_lpr_profile(header_combined):
            phones, norm_phones, tgs = _extract_contacts(about_text)
            if (norm_phones or tgs) and not any(f"tg_{u.lower()}" in seen for u in tgs) and not any(f"ph_{p}" in seen for p in norm_phones):
                for p in norm_phones:
                    seen.add(f"ph_{p}")
                for u in tgs:
                    seen.add(f"tg_{u.lower()}")

                safe_title = str(chat_title).replace("<", "&lt;").replace(">", "&gt;")
                safe_about = clean_text(about_text)[:240].replace("<", "&lt;").replace(">", "&gt;")
                target_tg = tgs[0] if tgs else ""

                auto_status = ""
                if target_tg and auto_sent_count < MAX_B2B_AUTO_REPLIES and (time.monotonic() - start_ts < MAX_RUNTIME_SEC - 20):
                    try:
                        await asyncio.sleep(random.randint(12, 20))
                        with_photos = await asyncio.wait_for(
                            _send_kp_with_photos(client, target_tg, current_kp, header_combined),
                            timeout=15.0
                        )
                        auto_sent_count += 1
                        photo_tag = " + фото 3D-кассет" if with_photos else ""
                        auto_status = f"\n✅ <b>КП-опрос{photo_tag} отправлен руководителю/бюро (@{target_tg})</b>"
                    except Exception:
                        pass

                action_btns = []
                if norm_phones:
                    wa_url = f"https://wa.me/{norm_phones[0]}?text={urllib.parse.quote(current_kp)}"
                    action_btns.append(f'<a href="{wa_url}">💬 Отправить в WhatsApp в 1 клик</a>')
                if target_tg:
                    action_btns.append(f'<a href="https://t.me/{target_tg}">✈️ Написать в Telegram (@{target_tg})</a>')
                elif chat_uname:
                    action_btns.append(f'<a href="https://t.me/{chat_uname}">📢 Канал бюро (@{chat_uname})</a>')

                p_str = ", ".join(dict.fromkeys(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in tgs) if tgs else (f"@{chat_uname}" if chat_uname else "—")

                found_contacts.append(
                    f"🏛 <b>{safe_title}</b> (Профиль бюро)\n"
                    f"📞 Тел: {p_str} | 💬 TG: {t_str}\n"
                    f"📝 {safe_about}...{auto_status}\n"
                    f"{' | '.join(action_btns)}"
                )

        # 2. Проверяем сообщения внутри открытых чатов только от ЛПР
        try:
            async for msg in client.iter_messages(chat, limit=12):
                if time.monotonic() - start_ts > MAX_RUNTIME_SEC:
                    break
                if not msg or not msg.message:
                    continue
                if msg.date and msg.date < cutoff_date:
                    continue

                text = clean_text(msg.message)
                if len(text) < 35 or not _is_lpr_profile(text):
                    continue

                fp = get_text_fingerprint(text)
                if fp and (f"fp_{fp}" in seen or f"b2b_fp_{fp}" in seen):
                    continue

                phones, norm_phones, raw_tgs = _extract_contacts(text)
                sender_username = ""
                try:
                    sender = await asyncio.wait_for(msg.get_sender(), timeout=4.0)
                    s_un = getattr(sender, "username", "") or ""
                    if s_un and s_un.lower() not in BLOCKED_TG_USERS and not s_un.lower().endswith("bot"):
                        sender_username = s_un
                except Exception:
                    pass

                tgs = list(dict.fromkeys(raw_tgs + ([sender_username] if sender_username else [])))
                if not norm_phones and not tgs:
                    continue

                if any(f"ph_{p}" in seen for p in norm_phones) or any(f"tg_{u.lower()}" in seen for u in tgs):
                    continue

                if fp:
                    seen.add(f"fp_{fp}")
                for p in norm_phones:
                    seen.add(f"ph_{p}")
                for u in tgs:
                    seen.add(f"tg_{u.lower()}")

                safe_title = str(chat_title).replace("<", "&lt;").replace(">", "&gt;")
                safe_snippet = text[:240].replace("<", "&lt;").replace(">", "&gt;")
                target_tg = tgs[0] if tgs else ""

                auto_status = ""
                if target_tg and auto_sent_count < MAX_B2B_AUTO_REPLIES and (time.monotonic() - start_ts < MAX_RUNTIME_SEC - 20):
                    try:
                        await asyncio.sleep(random.randint(12, 20))
                        with_photos = await asyncio.wait_for(
                            _send_kp_with_photos(client, target_tg, current_kp, f"{chat_title} {text}"),
                            timeout=15.0
                        )
                        auto_sent_count += 1
                        photo_tag = " + фото 3D-кассет" if with_photos else ""
                        auto_status = f"\n✅ <b>КП-опрос{photo_tag} отправлен в Telegram (@{target_tg})</b>"
                    except Exception:
                        pass

                action_btns = []
                if norm_phones:
                    wa_url = f"https://wa.me/{norm_phones[0]}?text={urllib.parse.quote(current_kp)}"
                    action_btns.append(f'<a href="{wa_url}">💬 Отправить в WhatsApp в 1 клик</a>')
                if target_tg:
                    action_btns.append(f'<a href="https://t.me/{target_tg}">✈️ Написать в Telegram (@{target_tg})</a>')

                p_str = ", ".join(dict.fromkeys(phones)) if phones else "—"
                t_str = ", ".join(f"@{u}" for u in tgs) if tgs else "—"

                found_contacts.append(
                    f"🏛 <b>{safe_title}</b>\n"
                    f"📞 Тел: {p_str} | 💬 TG: {t_str}\n"
                    f"📝 {safe_snippet}...{auto_status}\n"
                    f"{' | '.join(action_btns)}"
                )
            await asyncio.sleep(0.3)
        except AuthKeyDuplicatedError:
            break
        except Exception:
            continue

    print(f"[B2B-Охотник] Найдено целевых бюро/компаний: {len(found_contacts)} | Автоотправлено КП: {auto_sent_count}")
    return found_contacts
