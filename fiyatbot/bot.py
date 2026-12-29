import logging
import time

from .http import ApiError

log = logging.getLogger("fiyatbot")
ALERT_AFTER = 3  # art arda bu kadar başarısız taramadan sonra haber ver


class Bot:
    def __init__(self, source, store, telegram):
        self.source, self.store, self.telegram = source, store, telegram
        self.failures = 0
        self.alerted = False

    def scan(self) -> int:
        """Bir tarama yapar, gönderilen bildirim sayısını döner."""
        found = self.source.finds(self.store.is_new)
        sent = 0
        for find in found:
            if find.text:
                self.telegram.send(find.text)
                sent += 1
            # Gönderim hata verirse buraya gelinmez; sonraki taramada yeniden denenir.
            self.store.mark(find.id, find.price)
        log.info("%s: %d yeni bakıldı, %d bildirildi", self.source.name, len(found), sent)
        return sent

    def tick(self) -> None:
        """Taramayı yapar; hata sürerse bir kez, düzelince bir kez haber verir."""
        try:
            self.scan()
        except Exception as exc:
            self.failures += 1
            reason = str(exc) if isinstance(exc, ApiError) else type(exc).__name__
            log.error("Tarama başarısız (%d): %s", self.failures, reason,
                      exc_info=not isinstance(exc, ApiError))
            if self.failures >= ALERT_AFTER and not self.alerted:
                self.alerted = self._notify(
                    f"⚠️ {self.source.name} taraması çalışmıyor: {reason}. Denemeye devam ediyorum.")
            return
        self.failures = 0
        if self.alerted and self._notify(f"✅ {self.source.name} taraması yeniden çalışıyor."):
            self.alerted = False

    def _notify(self, text: str) -> bool:
        try:
            self.telegram.send(text)
            return True
        except ApiError as exc:
            log.error("Uyarı gönderilemedi: %s", exc)
            return False


def run(bots: list[Bot], minutes: float) -> None:
    while True:
        for bot in bots:
            bot.tick()
        time.sleep(minutes * 60)
