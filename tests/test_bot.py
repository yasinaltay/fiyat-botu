import json
from dataclasses import replace
from datetime import datetime, timezone

import pytest
import requests

from fiyatbot import http
from fiyatbot.bot import Bot
from fiyatbot.config import Config
from fiyatbot.deals import Candidate, Find, Offer, euro, is_deal, message
from fiyatbot.http import ApiError
from fiyatbot.keepa import Keepa
from fiyatbot.mydealz import Mydealz, cents, reference, store_link
from fiyatbot.store import Store
from fiyatbot.translate import Summary, Translator

CFG = Config()
AMAZON = replace(CFG, stores="amazon,ebay")
GOOD = Offer("A1", "Sony <XM5> & Co", "https://www.amazon.de/dp/A1", 5900, 32900,
             sales_drops=30, is_amazon=True, seller="Amazon")


@pytest.mark.parametrize("change,expected", [
    ({}, True),
    ({"price": 16450}, True),          # tam %50
    ({"price": 16451}, False),
    ({"price": None}, False),          # stokta yok
    ({"avg90": None}, False),          # geçmiş yok
    ({"price": 500, "avg90": 1999}, False),
    ({"sales_drops": 4}, False),
    ({"is_amazon": False, "seller": None}, False),
    ({"is_amazon": False, "seller": "X", "seller_rating": 95, "seller_reviews": 500}, True),
    ({"is_amazon": False, "seller": "X", "seller_rating": 79, "seller_reviews": 500}, False),
    ({"is_amazon": False, "seller": "X", "seller_rating": 100, "seller_reviews": 3}, False),
])
def test_is_deal(change, expected):
    assert is_deal(replace(GOOD, **change), CFG) is expected


def test_message():
    text = message(GOOD, CFG)
    assert "Muhtemel fiyat hatası (%82 düşük)" in text
    assert "59,00 €" in text and "329,00 €" in text
    assert "Sony &lt;XM5&gt; &amp; Co" in text
    assert "Çok ucuz" in message(replace(GOOD, price=15000), CFG)
    assert euro(123456) == "1.234,56 €"


def test_store():
    store = Store(":memory:")
    assert store.is_new("A", 1000, now=0)
    store.mark("A", 1000, now=0)
    assert not store.is_new("A", 950, now=10)
    assert store.is_new("A", 900, now=10)
    store.mark("B", 0, now=0)          # fiyatı bilinmeyen tekrar gelmesin
    assert not store.is_new("B", 0, now=10)
    assert store.is_new("A", 1000, now=8 * 24 * 3600)


def test_config():
    env = {"TELEGRAM_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"}
    assert Config.from_env({**env, "CHEAP_PERCENT": "60"}).cheap_percent == 60
    for bad in ({}, {**env, "CHEAP_PERCENT": "abc"}, {**env, "CHEAP_PERCENT": "90"},
                {**env, "SCAN_MINUTES": "0"}):
        with pytest.raises(ValueError):
            Config.from_env(bad)


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data


def prices(value):
    return [-1] * 18 + [value] + [-1] * 5


def test_keepa(monkeypatch):
    calls = []

    def product(asin, **stats):
        return {"asin": asin, "title": "<b>Kulaklık</b> &amp; kılıf", "stats": {
            "current": prices(5900), "avg90": prices(32900), "salesRankDrops90": 30, **stats}}

    def request(method, url, params, **_):
        path = url.rsplit("/", 1)[1]
        calls.append((path, params))
        return FakeResponse({
            "deal": {"deals": {"dr": [{"asin": "A1", "current": prices(5900)},
                                      {"asin": "A2", "current": prices(-1)}]}},
            "product": {"products": [product("A1", buyBoxIsAmazon=True, buyBoxSellerId="AMZ"),
                                     product("A3", buyBoxSellerId="S1"),
                                     {"asin": "A4", "stats": None}, None]},
            "seller": {"sellers": {"S1": {"sellerName": "Shop", "currentRating": 97,
                                          "currentRatingCount": 900}}},
        }[path])

    monkeypatch.setattr(http.requests, "request", request)
    keepa = Keepa(Config(keepa_key="secret"))
    assert keepa.candidates(50) == [Candidate("A1", 5900)]
    selection = json.loads(calls[0][1]["selection"])
    assert selection["domainId"] == 3 and selection["deltaPercentRange"] == [50, 100]

    offers = keepa.offers(["A1", "A3", "A4"])
    assert (offers["A1"].title, offers["A1"].seller) == ("Kulaklık & kılıf", "Amazon")
    assert (offers["A3"].seller, offers["A3"].seller_rating) == ("Shop", 97)
    assert is_deal(offers["A3"], CFG) and not is_deal(offers["A4"], CFG)
    assert calls[-1][1]["seller"] == "S1"
    assert [f.id for f in keepa.finds(lambda *_: True) if f.text] == ["A1"]
    keepa.offers(["A3"])
    assert [c[0] for c in calls].count("seller") == 1  # satıcı önbellekte


def test_errors_never_contain_the_key(monkeypatch):
    def broken(*a, **k):
        raise requests.ConnectionError("https://api.keepa.com/deal?key=secret")

    monkeypatch.setattr(http.requests, "request", broken)
    with pytest.raises(ApiError) as exc:
        Keepa(Config(keepa_key="secret")).candidates(50)
    assert "secret" not in str(exc.value) and exc.value.__cause__ is None
    monkeypatch.setattr(http.requests, "request", lambda *a, **k: FakeResponse({}, 429))
    with pytest.raises(ApiError, match="429"):
        Keepa(Config(keepa_key="secret")).candidates(50)


class FakeSource:
    name = "Amazon.de"
    error = None

    def finds(self, is_new):
        if self.error:
            raise self.error
        return [f for f in (Find("A1", 5900, "fırsat"), Find("A2", 100)) if is_new(f.id, f.price)]


class FakeTelegram:
    def __init__(self):
        self.sent, self.down = [], False

    def send(self, text):
        if self.down:
            raise ApiError("Telegram HTTP 500")
        self.sent.append(text)


def make_bot():
    return Bot(FakeSource(), Store(":memory:"), FakeTelegram())


def test_scan_sends_once():
    bot = make_bot()
    assert bot.scan() == 1
    assert bot.scan() == 0


def test_unsent_deal_is_retried():
    bot = make_bot()
    bot.telegram.down = True
    bot.tick()
    bot.telegram.down = False
    bot.tick()
    assert len(bot.telegram.sent) == 1


def test_alerts_once_and_on_recovery():
    bot = make_bot()
    bot.source.error = ApiError("Keepa HTTP 402")
    for _ in range(5):
        bot.tick()
    assert len(bot.telegram.sent) == 1 and "402" in bot.telegram.sent[0]
    bot.source.error = None
    bot.tick()
    assert "yeniden çalışıyor" in bot.telegram.sent[-1]
    assert len(bot.telegram.sent) == 3


FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:pepper="http://www.pepper.com/rss" version="2.0"><channel><title>x</title>
<item><pepper:merchant name="Amazon" price="8,99€"/>
<title><![CDATA[ PUMA Trinkflasche &amp; Co <neu> [Prime] ]]></title>
<description><![CDATA[<br />Vergleichspreis (Idealo): ca. 21,98 € (ab 10,99 € pro Stück), UVP von 29,90 €
<a href="https://www.amazon.de/dp/B00C9HSWWU?tag=x" target="_blank">Amazon</a>]]></description>
<link>https://www.mydealz.de/deals/puma-2902671?utm_source=rss</link>
<pubDate>Sun, 27 Dec 2026 22:15:23 +0100</pubDate>
<guid>https://www.mydealz.de/deals/puma-2902671</guid></item>
<item><pepper:merchant name="Raleo" price="103,90€"/><title>Rohr</title>
<pubDate>Sun, 27 Dec 2026 21:00:00 +0100</pubDate>
<guid>https://www.mydealz.de/deals/rohr-2901472</guid></item>
<item><title>Magazasiz</title><pubDate>Sun, 27 Dec 2026 20:00:00 +0100</pubDate>
<guid>https://www.mydealz.de/deals/magazasiz-5</guid></item>
<item><pepper:merchant name="Amazon" price="10,84€"/><title>Eski</title>
<pubDate>Sat, 26 Dec 2026 10:05:53 +0100</pubDate>
<guid>https://www.mydealz.de/deals/eski-2902264</guid></item>
<item><title>Bozuk</title></item>
</channel></rss>"""


def test_mydealz(monkeypatch):
    response = FakeResponse(None)
    response.content = FEED.encode()
    monkeypatch.setattr(http.requests, "request", lambda *a, **k: response)
    now = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)

    [find] = Mydealz(AMAZON, "gruppe/preisfehler").finds(lambda *_: True, now)
    assert (find.id, find.price) == ("mydealz:2902671", 899)
    assert "PUMA Trinkflasche &amp; Co &lt;neu&gt; [Prime]" in find.text
    assert "/visit/" not in find.text
    assert "·  %59 indirim" in find.text and "8,99 €</b>  (normal fiyat: 21,98 €)" in find.text
    assert 'href="https://www.amazon.de/dp/B00C9HSWWU"' in find.text

    everything = Mydealz(CFG, "gruppe/preisfehler").finds(lambda *_: True, now)
    assert [f.id for f in everything] == ["mydealz:5", "mydealz:2901472", "mydealz:2902671"]
    assert "mydealz.de/visit/threadmain/2901472" in everything[1].text  # ürün linki yoksa yönlendirme
    assert " indirim" not in everything[1].text
    assert Mydealz(AMAZON, "gruppe/preisfehler").finds(lambda *_: False, now) == []

    assert "FİYAT HATASI" in find.text
    [deal] = Mydealz(AMAZON, "gruppe/elektronik").finds(lambda *_: True, now)
    assert "İNDİRİM" in deal.text and deal.id == find.id  # iki akıştan bir kez gelir
    assert len(Mydealz(CFG, "gruppe/elektronik").finds(lambda *_: True, now)) == 1  # oransızlar elenir
    assert Mydealz(replace(CFG, min_discount=60), "gruppe/elektronik").finds(lambda *_: True, now) == []
    response.content = FEED.replace("Vergleichspreis", "x").replace("Idealo", "x").encode()
    assert Mydealz(CFG, "gruppe/elektronik").finds(lambda *_: True, now) == []  # yalnız UVP yetmez
    response.content = FEED.replace("/dp/", "/x/").encode()
    [no_link] = Mydealz(AMAZON, "gruppe/elektronik").finds(lambda *_: True, now)
    assert 'visit/threadmain/2902671">🛒 Ürüne git' in no_link.text
    response.content = FEED.replace("PUMA", "Preisfehler PUMA").encode()
    assert "FİYAT HATASI" in Mydealz(AMAZON, "gruppe/elektronik").finds(lambda *_: True, now)[0].text

    for bad in (b"<html><br>", b"<html></html>"):
        response.content = bad
        with pytest.raises(ApiError):
            Mydealz(AMAZON, "gruppe/preisfehler").finds(lambda *_: True, now)


def test_cents():
    assert [cents(p) for p in ("8,99€", "1.234,56€", "10€", "4,5€", "", "gratis")] == [
        899, 123456, 1000, 450, 0, 0]


def test_reference():
    assert reference("TV für 999€ statt 1.499€", "UVP 1999€") == ("Normal fiyat", 149900)
    assert reference("TV", "PVG: 1.299,95 EUR") == ("Normal fiyat", 129995)
    assert reference("TV", "<b>UVP</b> liegt bei 50€") == ("Liste fiyatı", 5000)
    assert reference("TV", "1€ Versand statt 5€") is None
    assert reference("TV", "Preisvergleich 29.90 €") is None  # belirsiz biçim


def test_store_link():
    def a(url):
        return f'<a href="{url}">x</a>'
    one, two = "https://www.amazon.de/x/dp/B00C9HSWWU?a=1", "https://www.amazon.de/dp/B000000002"
    assert store_link("Amazon", a(one) + a(one)) == "https://www.amazon.de/dp/B00C9HSWWU"
    assert store_link("Amazon", a(one) + a(two)) is None
    assert store_link("Amazon", a("https://www.idealo.de/x")) is None
    assert store_link("Amazon", a("https://amazon.de.evil.com/dp/B00C9HSWWU")) is None
    assert store_link("MediaMarkt", a("https://www.mediamarkt.de/p/1?a=1&amp;b=2")) == \
        "https://www.mediamarkt.de/p/1?a=1&b=2"
    assert store_link("MediaMarkt", a("https://mediamarkt.de.evil.com/p/1")) is None
    assert store_link("", a(one)) is None



def test_translation(monkeypatch):
    feed = FakeResponse(None)
    feed.content = FEED.encode()
    answer = {"urun": "PUMA <su> matarası", "ozet": "Hafif matara.", "sartlar": ["Prime gerekli", ""],
              "kupon": "UYDURMA"}
    calls = []

    def request(method, url, **kwargs):
        if "mydealz" in url:
            return feed
        calls.append(kwargs)
        if isinstance(answer, int):
            return FakeResponse({}, answer)
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": json.dumps(answer)}]}}]})

    monkeypatch.setattr(http.requests, "request", request)
    now = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)
    source = Mydealz(AMAZON, "gruppe/preisfehler", Translator("k", "m"))
    assert source.finds(lambda *_: False, now) == [] and not calls  # eski ilan çevrilmez

    text = source.finds(lambda *_: True, now)[0].text
    assert "<b>PUMA &lt;su&gt; matarası</b>" in text and "Hafif matara." in text
    assert source.sample(now) == text
    assert text.count("⚠️") == 1 and "UYDURMA" not in text  # ilanda olmayan kod gösterilmez
    assert Translator("k", "m").summarize("x", "Code UYDURMA").coupon == "UYDURMA"

    for answer in (429, [], {"urun": ""}, {"urun": None}, "metin"):
        assert "PUMA Trinkflasche" in source.finds(lambda *_: True, now)[0].text


def test_translation_retries_when_busy(monkeypatch):
    translator, waits, calls = Translator("k", "m"), [], []
    monkeypatch.setattr("fiyatbot.translate.time.sleep", waits.append)

    def summarize(title, body):
        calls.append(title)
        if len(calls) <= busy:
            raise ApiError("Gemini HTTP 503", 503)
        return Summary("Kulaklık")

    monkeypatch.setattr(translator, "summarize", summarize)
    busy = 2
    assert translator.summarize_or_original("Kopfhörer", "").product == "Kulaklık" and waits == [3, 8]
    busy = 99
    assert translator.summarize_or_original("Kopfhörer", "").product == "Kopfhörer"
