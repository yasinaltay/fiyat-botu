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
- Zamanlama: cron-job.org'daki "Fiyat botu" görevi 5 dakikada bir `fiyatbot.yml` iş akışını GitHub API'siyle (`workflow_dispatch`, `test: false`) başlatır. 29.12.2026 16:50 UTC'de otomatik tarama doğrulandı.
- GitHub'ın kendi zamanlaması da çalışıyor ama seyrek (29.12.2026'da 16:50 UTC'ye kadar yalnızca iki kez). Dış zamanlayıcı bu yüzden gerekli.
- cron-job.org, yalnızca bu depoya Actions yazma yetkisi olan `fiyat-botu-zamanlayici` adlı GitHub anahtarını kullanır. Test run 401 verirse anahtar geçersizdir: GitHub'da yenilenip görevin Authorization başlığına (`Bearer` + boşluk + anahtar) yapıştırılır.

## Açık işler

- GitHub anahtarının süresi 31.12.2027 olarak planlandı (GitHub'daki tarihi kontrol et). Bitmeden yenilenmezse cron-job.org taramaları durur.
