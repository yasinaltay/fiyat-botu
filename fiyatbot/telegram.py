import time

from .http import call


class Telegram:
    def __init__(self, token: str, chat_id: str):
        self._url = f"https://api.telegram.org/bot{token}/sendMessage"
        self._chat_id = chat_id

    def send(self, text: str) -> None:
        call("Telegram", "POST", self._url,
             json={"chat_id": self._chat_id, "text": text, "parse_mode": "HTML"})
        time.sleep(1)  # Telegram aynı sohbete saniyede yaklaşık bir mesaja izin verir
