import os
import requests

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send_telegram_alert(message: str, chat_id: str = None):
    """Gửi cảnh báo qua Telegram Bot dưới dạng tin nhắn HTML."""
    target_chat_id = chat_id or TELEGRAM_CHAT_ID
    if not TELEGRAM_BOT_TOKEN or not target_chat_id:
        print("[Telegram-Alert] Telegram configurations (TELEGRAM_BOT_TOKEN or target_chat_id) not found. Skipping alert.")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": target_chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            print("[Telegram-Alert] Alert message sent successfully.")
            return True
        else:
            print(f"[Telegram-Alert] Failed to send Telegram alert. Status: {response.status_code}, Response: {response.text}")
            return False
    except Exception as e:
        print(f"[Telegram-Alert] Error sending Telegram alert: {str(e)}")
        return False
