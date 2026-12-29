"""Keepa veri kaynağı. Fiyatlar kargo dahil buy box fiyatıdır, birimi cent."""
import html
import json
import re

from .config import Config
from .deals import Candidate, Find, Offer, is_deal, message
from .http import ApiError, call

API = "https://api.keepa.com"
DOMAIN_DE = 3
BUY_BOX_SHIPPING = 18
LAST_DAY = 0
NEWEST_FIRST = 1


def _at(values, index):
    """Dizideki pozitif değeri verir; yoksa (Keepa -1/-2 kullanır) None."""
    if not values or len(values) <= index:
        return None
    value = values[index]
    return value if value and value > 0 else None


class Keepa:
    name = "Amazon.de"

    def __init__(self, config: Config):
        self._config = config
        self._key = config.keepa_key
        self._sellers: dict[str, dict] = {}

    def _get(self, path: str, **params) -> dict:
        return call("Keepa", "GET", f"{API}/{path}", params={"key": self._key, **params})

    def finds(self, is_new) -> list[Find]:
        config = self._config
        fresh = [c for c in self.candidates(config.cheap_percent) if is_new(c.id, c.price)]
        fresh = fresh[:config.max_checks]
        offers = self.offers([c.id for c in fresh])
        return [Find(c.id, c.price, message(offer, config)
                     if (offer := offers.get(c.id)) and is_deal(offer, config) else None)
                for c in fresh]

    def candidates(self, min_percent: float) -> list[Candidate]:
        selection = {
            "page": 0,
            "domainId": DOMAIN_DE,
            "priceTypes": [BUY_BOX_SHIPPING],
            "dateRange": LAST_DAY,
            "deltaPercentRange": [int(min_percent), 100],
            "isRangeEnabled": True,
            "isFilterEnabled": True,
            "filterErotic": True,
            "sortType": NEWEST_FIRST,
        }
        data = self._get("deal", selection=json.dumps(selection))
        if not isinstance(data.get("deals"), dict):
            raise ApiError("Keepa yanıtında fırsat listesi yok")
        found = []
        for deal in data["deals"].get("dr") or []:
            price = _at(deal.get("current"), BUY_BOX_SHIPPING)
            if deal.get("asin") and price:
                found.append(Candidate(deal["asin"], price))
        return found

    def offers(self, ids: list[str]) -> dict[str, Offer]:
        """Ürünlerin güncel fiyatı, gerçek 90 gün ortalaması ve satıcısı."""
        if not ids:
            return {}
        data = self._get("product", domain=DOMAIN_DE, asin=",".join(ids),
                         stats=90, buybox=1, history=0)
        products = [p for p in data.get("products") or [] if p and p.get("asin")]
        self._load_sellers({
            stats["buyBoxSellerId"] for p in products
            if (stats := p.get("stats") or {}).get("buyBoxSellerId") not in (None, "-1", "-2")
            and not stats.get("buyBoxIsAmazon")
        })
        return {p["asin"]: self._offer(p) for p in products}

    def _load_sellers(self, ids: set[str]) -> None:
        missing = sorted(ids - self._sellers.keys())
        if missing:
            data = self._get("seller", domain=DOMAIN_DE, seller=",".join(missing))
            self._sellers.update(data.get("sellers") or {})

    def _offer(self, product: dict) -> Offer:
        stats = product.get("stats") or {}
        is_amazon = bool(stats.get("buyBoxIsAmazon"))
        seller = self._sellers.get(stats.get("buyBoxSellerId")) or {}
        title = html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", product.get("title") or ""))
        return Offer(
            id=product["asin"],
            title=title.strip() or product["asin"],
            url=f"https://www.amazon.de/dp/{product['asin']}",
            price=_at(stats.get("current"), BUY_BOX_SHIPPING),
            avg90=_at(stats.get("avg90"), BUY_BOX_SHIPPING),
            sales_drops=stats.get("salesRankDrops90") or 0,
            is_amazon=is_amazon,
            seller="Amazon" if is_amazon else seller.get("sellerName"),
            seller_rating=seller.get("currentRating") or 0,
            seller_reviews=seller.get("currentRatingCount") or 0,
        )
