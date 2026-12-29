# Notlar: fiyat-botu

Yeni sohbete başlarken önce bu dosyayı oku. Kullanıcıyla Türkçe, kısa ve sade yaz. Buraya şifre, anahtar ya da kişisel bilgi yazılmaz.
İş bitince "Güncel durum" ve "Açık işler" bölümlerini güncelle.
**Bu depo herkese açık.**

## Proje

mydealz fırsatlarını Türkçe Telegram mesajı olarak gönderen bot. Kurulum ve ayarlar: `README.md`. İş akışı: `.github/workflows/fiyatbot.yml`.

## Güncel durum (29.12.2026)

- Bot `ecc` deposundan buraya taşındı. `ecc`'deki eski iş akışı kapatıldı, güncel kod yalnızca burada.
- Gerçek tarama çalıştı: 11 fırsat gönderildi, aynı ilan ikinci kez gitmedi.
- Gemini 503 verirse 3 ve 8 saniye sonra yeniden denenir, yine olmazsa ilan Almanca gider. Testle doğrulandı, gerçek yoğunlukta görülmedi.
- Tarama sürerken birkaç kez daha başlatılırsa GitHub sıradakini iptal eder ("cancelled"), hata değildir.

## Açık işler

- Beş dakikalık zamanlama 29.12.2026 00:45 UTC'de henüz hiç tetiklenmemişti, o ana kadarki taramalar elle başlatıldı. Önce Actions sayfasında "schedule" ile başlayan çalışma var mı bak.
- Başlamıyorsa öneri: cron-job.org gibi dış bir zamanlayıcı, yalnızca bu depoya yetkili bir GitHub anahtarıyla.
