# Fiyat hatası botu: tasarım

**Amaç:** amazon.de'de fiyatı yanlış girilmiş veya normalinden çok ucuz ürünleri bulup Telegram'dan haber vermek.
**Neden (varsayım, kullanıcı doğrulamadı):** ürünleri ucuza alıp kullanmak ya da satmak.

## Hedefler
- Birkaç dakikada bir yeni fiyat düşüşlerini taramak.
- Fiyat 90 günlük ortalamanın en az %50 altındaysa bildirmek: %50-70 "çok ucuz", %70 ve üstü "muhtemel hata". Sınırlar ayarlanabilir.
- Mesajda ürün adı, şimdiki fiyat, 90 gün ortalaması, düşüş yüzdesi, satıcı ve link olması.
- Çok ucuz, az satan ve şüpheli satıcılı ürünleri elemek; aynı fırsatı tekrar göndermemek.
- Veri alınamazsa sessiz kalmamak, Telegram'dan bildirmek.

## Hedef dışı
- Otomatik satın alma, Amazon hesabına giriş, Amazon sayfalarını kazımak.
- İlk sürümde eBay, diğer ülkeler, birden çok kullanıcı.

## Kısıtlar
- Keepa API ücretli ve token sınırlı; tarama sıklığı buna uymalı. Fiyat ve token maliyetleri satın almadan önce Keepa'dan doğrulanmalı.
- Anahtarlar koda veya repoya yazılmaz, ortam değişkeninden okunur.
- Amazon hatalı fiyatlı siparişi iptal edebilir.

## Yaklaşımlar
1. **Keepa deals API (seçilen):** fiyat geçmişi ve yüzde filtresi hazır, Almanya destekleniyor. Aylık ücretli.
2. **Kendi fiyat geçmişimizi biriktirmek:** abonelik yok, ama işe yaraması aylar alır ve az ürün kapsar.
3. **Amazon sayfalarını kazımak:** kurallara aykırı, engellenir; elendi.

Kullanıcı Almanya'yı, Keepa'ya dayanan bu öneri üzerinden seçti.

## Yapanın kararları
- Python, tek süreç, gönderilenler için SQLite, bildirim için Telegram Bot API.
- Veri kaynağı ayrı bir parça olur; eBay sonradan ikinci kaynak olarak eklenir.
- Testler sahte veriyle çalışır, gerçek anahtar gerektirmez.

## Değişiklik: ücretsiz kaynak

Kullanıcı ücretsiz çalışmasını istedi. Varsayılan kaynak artık mydealz.de Preisfehler RSS akışı; Keepa, anahtar verilirse çalışan isteğe bağlı kaynak oldu. Kullanıcının isteğiyle bütün mağazalar ve popüler indirimler de açık. Bot GitHub Actions'ta yarım saatte bir çalışabilir.
