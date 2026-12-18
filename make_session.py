# Запустите этот скрипт ОДИН РАЗ у себя на ПК (или в Google Colab),
# введите номер телефона и код из Telegram, скопируйте полученную строку
# и вставьте её в GitHub -> Settings -> Secrets and variables -> Actions -> TG_SESSION.
# ВАЖНО: После этого НЕ запускайте poisk.py на своём компьютере, чтобы сессия не сгорела!

from telethon.sync import TelegramClient
from telethon.sessions import StringSession

API_ID = int(input("Введите TG_API_ID: ").strip())
API_HASH = input("Введите TG_API_HASH: ").strip()

with TelegramClient(StringSession(), API_ID, API_HASH) as client:
    print("\n=== ВАША НОВАЯ СТРОКА СЕССИИ (TG_SESSION) ===")
    print(client.session.save())
    print("==============================================")
