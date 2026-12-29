import sqlite3
import time

FORGET_SECONDS = 7 * 24 * 3600
CHEAPER = 0.9  # bakılmış ürüne, en az %10 daha ucuzlarsa yeniden bak


class Store:
    """Bakılmış ürünler: hem bildirilenler hem elenenler."""

    def __init__(self, path: str):
        self._db = sqlite3.connect(path)
        with self._db:
            self._db.execute("CREATE TABLE IF NOT EXISTS seen "
                             "(id TEXT PRIMARY KEY, price INTEGER, at REAL)")

    def is_new(self, id: str, price: int, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        row = self._db.execute("SELECT price, at FROM seen WHERE id = ?", (id,)).fetchone()
        return row is None or now - row[1] > FORGET_SECONDS or 0 < price <= row[0] * CHEAPER

    def mark(self, id: str, price: int, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO seen VALUES (?, ?, ?)", (id, price, now))
