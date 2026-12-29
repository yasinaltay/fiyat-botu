"""Hangi teklif bildirilir, mesaj nasıl görünür. Fiyatlar cent."""
import html
from dataclasses import dataclass

from .config import Config


@dataclass(frozen=True)
class Candidate:
    id: str
    price: int


@dataclass(frozen=True)
class Find:
    """Bir kaynağın baktığı ürün. text boşsa elenmiştir, bildirilmez."""
    id: str
    price: int
    text: str | None = None


@dataclass(frozen=True)
class Offer:
    id: str
    title: str
    url: str
    price: int | None
    avg90: int | None
    sales_drops: int = 0
    is_amazon: bool = False
    seller: str | None = None
    seller_rating: int = 0
    seller_reviews: int = 0

    @property
    def drop(self) -> float:
        """90 gün ortalamasına göre düşüş yüzdesi; veri yoksa 0."""
        if not self.price or not self.avg90:
            return 0
        return 100 * (self.avg90 - self.price) / self.avg90


def is_deal(offer: Offer, config: Config) -> bool:
    if offer.drop < config.cheap_percent:
        return False
    if offer.avg90 < config.min_avg_price * 100:
        return False
    if offer.sales_drops < config.min_sales_drops:
        return False
    return offer.is_amazon or (
        offer.seller is not None
        and offer.seller_rating >= config.min_seller_rating
        and offer.seller_reviews >= config.min_seller_reviews
    )


def euro(cents: int) -> str:
    text = f"{cents / 100:,.2f}"
    return text.translate(str.maketrans(",.", ".,")) + " €"


def message(offer: Offer, config: Config) -> str:
    label = "🔥 Muhtemel fiyat hatası" if offer.drop >= config.error_percent else "💸 Çok ucuz"
    title = offer.title if len(offer.title) <= 200 else offer.title[:199] + "…"
    return (
        f"<b>{label} (%{int(offer.drop)} düşük)</b>\n"
        f"{html.escape(title)}\n"
        f"Şimdi: <b>{euro(offer.price)}</b>   90 gün ort.: {euro(offer.avg90)}\n"
        f"Satıcı: {html.escape(offer.seller or 'bilinmiyor')}\n"
        f'<a href="{html.escape(offer.url)}">Ürüne git</a>'
    )
