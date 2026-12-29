"""mydealz.de RSS akışları: ücretsiz, fırsatları site kullanıcıları bulur."""
import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

from .config import Config
from .deals import Find, euro
from .http import ApiError, fetch
from .translate import Summary, Translator

FEEDS = "https://www.mydealz.de/rss/"
VISIT = "https://www.mydealz.de/visit/threadmain/"
MERCHANT = "{http://www.pepper.com/rss}merchant"
MAX_AGE = timedelta(hours=24)  # ilk çalıştırmada eski fırsatlar yağmasın


_AMOUNT = r"[^€\d]{0,40}((?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?)\s*(?:€|EUR)"
MARKET_PRICE = re.compile(r"\b(?:Vergleichspreise?|Preisvergleich|Bestpreis|PVG|VGP|Idealo|Ausgangspreis"
                          r"|(?:vorheriger|vorherigen|nächster|nächstbester) Preis)\b" + _AMOUNT, re.I)
INSTEAD_OF = re.compile(r"\bstatt\b" + _AMOUNT, re.I)
LIST_PRICE = re.compile(r"\bUVP\b" + _AMOUNT, re.I)


def plain(body: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).strip()


def reference(title: str, body: str) -> tuple[str, int] | None:
    """İlanda yazan normal fiyat: önce piyasa fiyatı, yoksa mağazanın liste fiyatı."""
    text = plain(body)
    # "statt" yalnızca başlıkta güvenilir; metinde kargo gibi şeyler için de geçiyor.
    for label, pattern, where in (("Normal fiyat", MARKET_PRICE, f"{title} {text}"),
                                  ("Normal fiyat", INSTEAD_OF, title),
                                  ("Liste fiyatı", LIST_PRICE, f"{title} {text}")):
        if match := pattern.search(where):
            return label, cents(match[1])
    return None


def store_link(store: str, body: str) -> str | None:
    """İlan metnindeki mağaza linki. Birden çok ürün varsa hangisi belli olmaz: None."""
    key = re.sub(r"\.\w+$", "", store.lower())
    key = re.sub(r"[^a-z0-9]", "", key)
    if not key:
        return None
    links = set()
    for href in re.findall(r'<a\s[^>]*href="(https?://[^"]+)"', body):
        url = html.unescape(href)
        parts = urlsplit(url)
        host = parts.netloc.lower()
        if "amazon" in key:
            genuine = re.fullmatch(r"(www\.)?amazon\.(com?\.)?[a-z]{2,3}", host)
            if genuine and (asin := re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", parts.path)):
                links.add(f"https://{host}/dp/{asin[1]}")
        elif key in host.split(".")[-2:][0].replace("-", "") and len(parts.path) > 1:
            links.add(url)
    return links.pop() if len(links) == 1 else None


def cents(price: str) -> int:
    """'1.234,56€' -> 123456; okunamazsa 0."""
    match = re.search(r"(\d[\d.]*)(?:,(\d{1,2}))?", price)
    if not match:
        return 0
    return int(match[1].replace(".", "")) * 100 + int((match[2] or "0").ljust(2, "0"))


@dataclass(frozen=True)
class Post:
    id: str
    title: str
    body: str
    store: str
    price: str
    url: str
    link: str
    is_error: bool
    percent: int
    normal: tuple[str, int] | None


def render(post: Post, summary: Summary) -> str:
    esc = html.escape
    title = "🔥 <b>FİYAT HATASI</b>" if post.is_error else "💸 <b>İNDİRİM</b>"
    price = f"💰 <b>{esc(post.price.replace('€', ' €') or 'Fiyat ilanda')}</b>"
    if post.percent:
        title += f"  ·  %{post.percent} indirim"
        price += f"  ({post.normal[0].lower()}: {euro(post.normal[1])})"
    lines = [title, "", f"<b>{esc(summary.product)}</b>", price,
             f"🏬 {esc(post.store or 'Mağaza belirtilmemiş')}"]
    if summary.text:
        lines += ["", esc(summary.text)]
    if summary.conditions or summary.coupon:
        lines.append("")
        lines += [f"⚠️ {esc(c)}" for c in summary.conditions]
        if summary.coupon:
            lines.append(f"🎟 Kupon: <code>{esc(summary.coupon)}</code>")
    lines += ["", f'<a href="{esc(post.link)}">🛒 Ürüne git</a>  ·  <a href="{esc(post.url)}">İlan</a>']
    return "\n".join(lines)


class Mydealz:
    def __init__(self, config: Config, feed: str, translator: Translator | None = None):
        self._translator = translator
        self.name = f"mydealz/{feed}"
        self._url = FEEDS + feed
        self._min_discount = config.min_discount
        self._errors_only = "preisfehler" in feed
        stores = [s.strip().lower() for s in config.stores.split(",") if s.strip()]
        self._stores = [] if "hepsi" in stores else stores

    def sample(self, now: datetime | None = None) -> str | None:
        """En yeni ilanın mesajı (deneme için); yalnızca bir çeviri harcar."""
        posts = self._posts(now or datetime.now(timezone.utc))
        return render(posts[0], self._summary(posts[0])) if posts else None

    def finds(self, is_new, now: datetime | None = None) -> list[Find]:
        posts = self._posts(now or datetime.now(timezone.utc))
        # Akış yeniden eskiye sıralı; mesajlar eskiden yeniye gitsin.
        # Çeviri hakkı boşa gitmesin diye yalnızca yeni ilanlar çevrilir.
        return [Find(p.id, cents(p.price), render(p, self._summary(p)))
                for p in reversed(posts) if is_new(p.id, cents(p.price))]

    def _posts(self, now: datetime) -> list[Post]:
        response = fetch(self.name, "GET", self._url, headers={"User-Agent": "fiyatbot/1.0"})
        try:
            channel = ET.fromstring(response.content).find("channel")
        except ET.ParseError:
            channel = None
        if channel is None:
            raise ApiError(f"{self.name} akışı okunamadı")
        return [p for item in channel.iter("item") if (p := self._post(item, now))]

    def _summary(self, post: Post) -> Summary:
        if not self._translator:
            return Summary(post.title)
        return self._translator.summarize_or_original(post.title, plain(post.body))

    def _post(self, item, now: datetime) -> Post | None:
        url = (item.findtext("guid") or "").strip()
        title = html.unescape(item.findtext("title") or "").strip()
        merchant = item.find(MERCHANT)
        store = merchant.get("name", "") if merchant is not None else ""
        price = merchant.get("price", "") if merchant is not None else ""
        try:
            published = parsedate_to_datetime((item.findtext("pubDate") or "").strip())
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
        if not url.startswith("https://") or not title or now - published > MAX_AGE:
            return None
        if self._stores and not any(s in store.lower() for s in self._stores):
            return None
        is_error = self._errors_only or "preisfehler" in title.lower()
        # Başlık değişince adres de değişebilir; sondaki numara sabit.
        number = re.search(r"-(\d+)$", url)
        body = item.findtext("description") or ""
        now_cents = cents(price)
        normal = reference(title, body)
        percent = 0
        if normal and 0 < now_cents < normal[1]:
            percent = 100 * (normal[1] - now_cents) // normal[1]
        # Liste fiyatı (UVP) çoğu zaman şişkindir, tek başına indirim sayılmaz.
        real_discount = percent if normal and normal[0] == "Normal fiyat" else 0
        if not is_error and real_discount < self._min_discount:
            return None
        # Metinde ürün linki yoksa mydealz'ın mağazaya yönlendiren adresi.
        link = store_link(store, body) or (f"{VISIT}{number[1]}" if number else url)
        return Post(f"mydealz:{number[1] if number else url}", title, body, store, price,
                    url, link, is_error, percent, normal)
