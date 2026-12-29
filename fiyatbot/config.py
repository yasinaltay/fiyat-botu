import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    telegram_token: str = ""
    telegram_chat_id: str = ""
    stores: str = "hepsi"          # ya da "amazon,ebay" gibi mydealz mağazaları
    # mydealz.de/rss/ altındaki akışlar. Grup akışları tam metin verir; "hot" metni kesiyor.
    feeds: str = "gruppe/preisfehler,gruppe/elektronik,gruppe/home-living,gruppe/fashion-accessoires"
    min_discount: float = 40       # mydealz indirimleri için en az yüzde (hatalar hep gelir)
    gemini_key: str = ""           # isteğe bağlı, Türkçe özet için
    gemini_model: str = "gemini-3.5-flash-lite"
    keepa_key: str = ""            # isteğe bağlı, ücretli Keepa taraması
    cheap_percent: float = 50      # bu düşüşten itibaren "çok ucuz"
    error_percent: float = 70      # bu düşüşten itibaren "muhtemel hata"
    min_avg_price: float = 20      # 90 gün ortalaması bunun altındaysa ele (€)
    min_sales_drops: int = 5       # 90 günde en az bu kadar satış belirtisi
    min_seller_rating: int = 80    # satıcının olumlu puan yüzdesi
    min_seller_reviews: int = 50
    scan_minutes: float = 5
    max_checks: int = 20           # tarama başına ayrıntılı bakılan ürün (token sınırı)
    db_path: str = "fiyatbot.db"

    @classmethod
    def from_env(cls, env=os.environ) -> "Config":
        values = {}
        for name, field in cls.__dataclass_fields__.items():
            raw = env.get(name.upper(), "").strip()
            if raw:
                try:
                    values[name] = field.type(raw)
                except ValueError:
                    raise ValueError(f"{name.upper()} sayı olmalı: {raw!r}") from None
        config = cls(**values)
        missing = [n.upper() for n in ("telegram_token", "telegram_chat_id")
                   if not getattr(config, n)]
        if missing:
            raise ValueError("Eksik ayar: " + ", ".join(missing))
        if not 10 <= config.cheap_percent <= config.error_percent < 100:
            raise ValueError("10 <= CHEAP_PERCENT <= ERROR_PERCENT < 100 olmalı")
        if config.scan_minutes <= 0 or not 1 <= config.max_checks <= 100:
            raise ValueError("SCAN_MINUTES pozitif, MAX_CHECKS 1-100 arası olmalı")
        return config
