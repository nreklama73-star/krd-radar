import os
import re
import smtplib
import urllib.parse
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from analyzer import clean_text, get_clean_pitch, select_portfolio_photos, is_safe_for_auto_reply

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
TG_RE = re.compile(r'(?:@|t\.me/)([a-zA-Z0-9_]{5,32})')

BLOCKED_EMAIL_DOMAINS = {
    "example.com", "domain.com", "sentry.io", "wixpress.com",
    "avito.ru", "youdo.com", "profi.ru", "vk.com", "mail.ru.invalid"
}

BLOCKED_TG = {
    "krd_tipich", "chp_krd", "krd_tipich_bot", "chpkrasnodar_bot",
    "stroyka_krd_bot", "kuban_krd", "che_anatoly", "tg_analytics_bot", "share"
}

SMTP_HOST = (os.environ.get("SMTP_HOST") or "smtp.yandex.ru").strip()
SMTP_PORT = int((os.environ.get("SMTP_PORT") or "465").strip())
SMTP_USER = (os.environ.get("SMTP_USER") or "").strip()
SMTP_PASS = (os.environ.get("SMTP_PASS") or "").strip()

MAX_EMAILS_PER_RUN = 10
MAX_TG_OUTREACH_PER_RUN = 3


def extract_lead_contacts(text: str) -> dict:
    emails = []
    for raw_em in EMAIL_RE.findall(text or ""):
        em = raw_em.lower().strip(".")
        domain = em.split("@")[-1]
        if domain not in BLOCKED_EMAIL_DOMAINS and not em.endswith((".png", ".jpg", ".webp", ".svg")):
            if em not in emails:
                emails.append(em)

    tgs = []
    for raw_tg in TG_RE.findall(text or ""):
        u = raw_tg.strip()
        if u.lower() not in BLOCKED_TG and not u.lower().endswith("bot"):
            if u not in tgs:
                tgs.append(u)

    return {"emails": emails, "tgs": tgs}


def _build_subject(lead_text: str) -> str:
    t = (lead_text or "").lower()
    if any(w in t for w in ("фасад", "кассет", "акп", "композит", "облицовк")):
        return "Расчёт и производство фасадных кассет из АКП — DEKOR-23"
    if any(w in t for w in ("вывеск", "букв", "лайтбокс", "неон")):
        return "Изготовление вывески и объёмных букв на ЧПУ — DEKOR-23"
    if any(w in t for w in ("столешниц", "подоконник", "камень", "барн")):
        return "Изделия из искусственного камня под заказ — DEKOR-23"
    if any(w in t for w in ("доск", "стейк", "менажниц", "ресторан", "кафе", "horeca")):
        return "Деревянная посуда и доски подачи с логотипом (HoReCa) — DEKOR-23"
    return "ЧПУ-фрезеровка и раскрой материалов по вашему ТЗ — DEKOR-23"


def send_email_kp(to_email: str, lead_text: str) -> bool:
    if not SMTP_USER or not SMTP_PASS or not to_email:
        return False

    pitch = get_clean_pitch(lead_text)
    subject = _build_subject(lead_text)
    photos = select_portfolio_photos(lead_text)

    msg = MIMEMultipart()
    msg["From"] = f"DEKOR-23 Производство <{SMTP_USER}>"
    msg["To"] = to_email
    msg["Subject"] = subject

    body = (
        f"{pitch}\n\n"
        "---\n"
        "С уважением, производственно-инженерное бюро DEKOR-23\n"
        "г. Краснодар, ул. Котлярова, 6\n"
        "Тел. / WhatsApp / Telegram: +7 927 117-92-01"
    )
    msg.attach(MIMEText(body, "plain", "utf-8"))

    for path in photos:
        try:
            with open(path, "rb") as img_f:
                img = MIMEImage(img_f.read(), name=os.path.basename(path))
                msg.attach(img)
        except Exception:
            continue

    try:
        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as server:
                server.login(SMTP_USER, SMTP_PASS)
                server.send_message(msg)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASS)
                server.send_message(msg)
        return True
    except Exception as e:
        print(f"[Автоотправка Email] Ошибка отправки на {to_email}: {e}")
        return False


async def auto_dispatch_leads(all_leads: list, seen: set, tg_client=None) -> list:
    """
    Проходит по найденным заявкам, извлекает Email и Telegram-контакты,
    подбирает профильное КП под задачу клиента и отправляет письма автоматически.
    """
    enriched_leads = []
    emails_sent = 0
    tgs_sent = 0

    for raw_lead in all_leads:
        lead_str = str(raw_lead)
        clean_lead = clean_text(lead_str)

        if not is_safe_for_auto_reply(clean_lead):
            enriched_leads.append(lead_str)
            continue

        contacts = extract_lead_contacts(lead_str)
        pitch = get_clean_pitch(clean_lead)
        dispatch_notes = []

        # 1. Автоотправка на Email (если найден адрес и настроены SMTP_USER/SMTP_PASS)
        for em in contacts["emails"]:
            em_key = f"sent_em_{em}"
            if em_key in seen or emails_sent >= MAX_EMAILS_PER_RUN:
                continue
            if send_email_kp(em, clean_lead):
                seen.add(em_key)
                emails_sent += 1
                dispatch_notes.append(f"📧 <b>Письмо с КП и фото отправлено на {em}</b>")

        # 2. Автоотправка в Telegram (если найден @username заказчика и активна сессия)
        if tg_client is not None:
            for u in contacts["tgs"]:
                tg_key = f"sent_tg_{u.lower()}"
                if tg_key in seen or tgs_sent >= MAX_TG_OUTREACH_PER_RUN:
                    continue
                try:
                    photos = select_portfolio_photos(clean_lead)
                    if photos:
                        await tg_client.send_file(u, photos, caption=pitch[:1024])
                    else:
                        await tg_client.send_message(u, pitch)
                    seen.add(tg_key)
                    tgs_sent += 1
                    dispatch_notes.append(f"✈️ <b>Профильное КП отправлено в TG (@{u})</b>")
                except Exception:
                    pass

        if dispatch_notes:
            lead_str = lead_str + "\n\n" + "\n".join(dispatch_notes)

        enriched_leads.append(lead_str)

    if emails_sent or tgs_sent:
        print(f"[Автоотправщик КП] Отправлено Email: {emails_sent} | Отправлено в TG: {tgs_sent}")
    return enriched_leads
