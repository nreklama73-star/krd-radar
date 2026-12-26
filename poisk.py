import os
import re
import html
import asyncio
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import AuthKeyDuplicatedError, SecurityError

from scout_1_tg import run_tg_scout
from scout_2_vk import run_vk_scout
from scout_3_web import run_web_scout
from scout_4_b2b_hunter import run_b2b_hunter

try:
    from scout_5_tenders import run_tenders_scout
except Exception:
    def run_tenders_scout(seen): return []

try:
    from scout_6_max import run_max_scout
except Exception:
    def run_max_scout(seen): return []

try:
    from analyzer import print_ai_stats
except Exception:
    def print_ai_stats(): pass

HISTORY_FILE = "history.txt"
BOT_TOKEN = (
    os.environ.get("TG_BOT_TOKEN")
    or os.environ.get("BOT_TOKEN")
    or os.environ.get("TELEGRAM_BOT_TOKEN")
    or ""
)
CHAT_ID = (
    os.environ.get("CHAT_ID")
    or os.environ.get("TG_CHAT_ID")
    or os.environ.get("TELEGRAM_CHAT_ID")
    or ""
)


class OrderedSeen(set):
    def __init__(self, iterable=()):
        super().__init__()
        self._order = []
        for item in iterable:
            self.add(item)

    def add(self, item):
        if item not in self:
            super().add(item)
            self._order.append(item)

    def tail(self, limit=8000):
        return self._order[-limit:]


def load_seen() -> OrderedSeen:
    if not os.path.exists(HISTORY_FILE):
        return OrderedSeen()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return OrderedSeen(line.strip() for line in f if line.strip())


def save_seen(seen):
    if isinstance(seen, OrderedSeen):
        items = seen.tail(8000)
    else:
        items = list(seen)[-8000:]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        for item in items:
            f.write(item + "\n")


_ALLOWED_TAG_RE = re.compile(r'<(/?(?:b|strong|i|em|u|ins|s|strike|del|code|pre))>', re.IGNORECASE)
_ALLOWED_A_RE = re.compile(r'<a\s+href=["\']([^"\']+)["\']\s*>', re.IGNORECASE)
_ALLOWED_A_CLOSE_RE = re.compile(r'</a>', re.IGNORECASE)


def sanitize_tg_html(text: str) -> str:
    """Экранирует спецсимволы (<, >, &), сохраняя только разрешённые Telegram HTML-теги."""
    if not text:
        return ""
    placeholders = []

    def _keep_tag(match):
        placeholders.append(match.group(0))
        return f"\x00TG_TAG_{len(placeholders) - 1}\x00"

    def _keep_a(match):
        href = html.escape(match.group(1), quote=True)
        placeholders.append(f'<a href="{href}">')
        return f"\x00TG_TAG_{len(placeholders) - 1}\x00"

    protected = _ALLOWED_TAG_RE.sub(_keep_tag, str(text))
    protected = _ALLOWED_A_RE.sub(_keep_a, protected)
    protected = _ALLOWED_A_CLOSE_RE.sub(_keep_tag, protected)

    escaped = html.escape(protected, quote=False)

    for idx, tag in enumerate(placeholders):
        escaped = escaped.replace(f"\x00TG_TAG_{idx}\x00", tag)

    return escaped


def _strip_tg_tags(text: str) -> str:
    clean = re.sub(r'</?(?:b|strong|i|em|u|ins|s|strike|del|code|pre|a)(?:\s[^>]*)?>', '', str(text), flags=re.IGNORECASE)
    return clean


def send_tg_html(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("[Отправка TG] Не заданы TG_BOT_TOKEN или CHAT_ID.")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    safe_text = sanitize_tg_html(text)[:4000]
    payload = {
        "chat_id": CHAT_ID,
        "text": safe_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    data = urllib.parse.urlencode(payload).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"[Отправка TG] Ошибка HTML ({e}), пробую без разметки...")
        payload.pop("parse_mode", None)
        payload["text"] = _strip_tg_tags(text)[:4000]
        data = urllib.parse.urlencode(payload).encode("utf-8")
        try:
            urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15)
        except Exception as e2:
            print(f"[Отправка TG] Повторная ошибка: {e2}")


async def _run_tg_pipeline(seen, api_id, api_hash, tg_session):
    client = TelegramClient(
        StringSession(tg_session),
        int(api_id),
        api_hash,
        connection_retries=2,
        retry_delay=2,
        timeout=15
    )
    tg_leads = []
    b2b_contacts = []
    try:
        await asyncio.wait_for(client.connect(), timeout=20)
        if await asyncio.wait_for(client.is_user_authorized(), timeout=15):
            tg_leads = await asyncio.wait_for(run_tg_scout(seen, client), timeout=180)
            b2b_contacts = await asyncio.wait_for(run_b2b_hunter(seen, client), timeout=120)
        else:
            print("[TG] Сессия не авторизована.")
    except asyncio.TimeoutError:
        print("[TG] Таймаут подключения или работы сессии — переходим к VK и Web.")
    except (AuthKeyDuplicatedError, SecurityError) as e:
        print(f"[TG] Ошибка безопасности/дубля сессии ({type(e).__name__}) — переходим к VK и Web.")
    except Exception as e:
        print(f"[TG] Ошибка клиента ({type(e).__name__}: {e}) — переходим к VK и Web.")
    finally:
        try:
            await asyncio.wait_for(client.disconnect(), timeout=5)
        except Exception:
            pass
    return tg_leads, b2b_contacts


async def main():
    print("=== Запуск системы поиска клиентов DEKOR-23 ===")
    seen = load_seen()
    msk_now = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime("%d.%m %H:%M МСК")

    api_id = os.environ.get("TG_API_ID")
    api_hash = os.environ.get("TG_API_HASH")
    tg_session = os.environ.get("TG_SESSION")

    tg_leads = []
    b2b_contacts = []

    if api_id and api_hash and tg_session:
        tg_leads, b2b_contacts = await _run_tg_pipeline(seen, api_id, api_hash, tg_session)
    else:
        print("[TG] Пропущен: не заданы TG_API_ID / TG_API_HASH / TG_SESSION")

    vk_raw = run_vk_scout(seen)
    vk_leads = []
    for item in vk_raw:
        if isinstance(item, tuple) and len(item) >= 3:
            vk_leads.append(f"<b>{html.escape(str(item[0]))}</b>\n🔗 {html.escape(str(item[1]))}\n\n{html.escape(str(item[2]))}")
        else:
            vk_leads.append(str(item))

    web_raw = run_web_scout(seen)
    web_leads = []
    for item in web_raw:
        if isinstance(item, tuple) and len(item) >= 3:
            web_leads.append(f"<b>{html.escape(str(item[0]))}</b>\n🔗 {html.escape(str(item[1]))}\n\n{html.escape(str(item[2]))}")
        else:
            web_leads.append(str(item))

    tender_leads = run_tenders_scout(seen)
    max_leads = run_max_scout(seen)

    all_hot = tg_leads + vk_leads + web_leads + tender_leads + max_leads

    for lead in all_hot:
        send_tg_html(f"🎯 <b>НОВАЯ ЗАЯВКА DEKOR-23 ({msk_now})</b>\n\n{lead}")

    if b2b_contacts:
        chunk = f"📇 <b>НОВЫЕ ЦЕЛЕВЫЕ B2B-КОНТАКТЫ ({len(b2b_contacts)}) — {msk_now}</b>\n\n"
        for c in b2b_contacts:
            if len(chunk) + len(c) > 3600:
                send_tg_html(chunk)
                chunk = ""
            chunk += c + "\n\n"
        if chunk.strip():
            send_tg_html(chunk)

    save_seen(seen)
    print_ai_stats()
    print(f"Итог цикла DEKOR-23: горячих={len(all_hot)}, B2B={len(b2b_contacts)}")


if __name__ == "__main__":
    asyncio.run(main())
