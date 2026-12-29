# Fiyat hatası botu

Almanya'daki fiyat hatalarını ve indirimleri Telegram'dan haber verir. Satın alma yapmaz, mağaza hesabına girmez.

- **mydealz (ücretsiz, varsayılan):** mydealz.de'de son 24 saatte paylaşılan fiyat hataları (🔥) ve elektronik, ev, moda kategorilerinde piyasa fiyatından en az %40 ucuz ürünler (💸), bütün mağazalar. İlanda karşılaştırma fiyatı yazmıyorsa indirim olarak gönderilmez.
- **Keepa (ücretli, isteğe bağlı):** `KEEPA_KEY` verilirse amazon.de'de fiyatı 90 gün ortalamasından en az %50 düşük ürünleri de arar.

## Telegram

1. @BotFather'a `/newbot` yaz, verdiği token'ı kopyala.
2. Kendi botuna bir mesaj at, sonra tarayıcıda `https://api.telegram.org/bot<TOKEN>/getUpdates` adresini aç. `"chat":{"id":` yanındaki sayı chat ID'dir.

Token'ı kimseyle paylaşma.

## GitHub'da çalıştırma (bilgisayar gerekmez)

Dosyalar `main` dalında olmalı.

1. Depoda **Settings → Secrets and variables → Actions → New repository secret** ile `TELEGRAM_TOKEN` ve `TELEGRAM_CHAT_ID` ekle.
2. **Actions → Fiyat botu → Run workflow** ile dene. Telegram'a "Fiyat botu bağlandı" mesajı gelmeli.

Sonra 5 dakikada bir kendiliğinden çalışır; GitHub yoğunken gecikebilir. Aynı sayfanın **Variables** sekmesinde `STORES` ile mağazaları (`amazon,ebay`), `FEEDS` ile akışları (`gruppe/preisfehler` yalnızca fiyat hataları), `MIN_DISCOUNT` ile en düşük indirim yüzdesini değiştirebilirsin.

## Türkçe özet

https://aistudio.google.com/apikey adresinden ücretsiz bir Gemini anahtarı alıp `GEMINI_KEY` adıyla secret olarak ekle. Anahtar yoksa veya servis yanıt vermezse ilanlar Almanca başlıkla gelir. İlan metinleri (herkese açık) Google'a gönderilir.

## Kendi bilgisayarında çalıştırma

Linux/macOS, Python 3.10+. `.env.example` dosyasını `.env` adıyla kopyalayıp doldur.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
set -a; . ./.env; set +a
python -m fiyatbot --test   # bağlantıları dener, Telegram'a mesaj atar
python -m fiyatbot          # 5 dakikada bir tarar
```

`--once` tek tarama yapıp çıkar.

## Keepa token kullanımı

Belgelere göre tarama 5, ürün 3, satıcı 1 token harcar. Varsayılan ayarlar tarama başına en çok yaklaşık 85 token kullanır. Hak dolarsa `MAX_CHECKS` değerini düşür.

## Test

```bash
pip install pytest && python -m pytest
```
