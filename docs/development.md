# Metin2 Origins istemci geliştirme rehberi

1. Çalışma ağacını kontrol et, `main` dalına geç ve `git pull --ff-only origin main` çalıştır. Kendi çalışma dalını bu uçtan aç.
2. Değişiklikleri istemci deposuna PR olarak gönder. Değişen işlevi, test edilen commit’i, Windows derlemesi ve `release-check` bağlantılarını ekle. Launcher ve ağ değişikliklerinde izole test kapsamını yaz.
3. Başka bir yetkili geliştirici değişikliği inceler. Yeni commit geldiğinde etkilenmiş kontrolleri tekrar çalıştır ve incelemeyi yenile.
4. Kaynak PR’ı ile oyuncu yayını ayrı işlemlerdir. Yayın adımı için test edilmiş sürüm ve geri dönüş noktası [yayın rehberinde](release-workflow.md) belirtilir.

Çalışma ağacı temiz değilse veya `--ff-only` başarısız olursa çalışmayı koru. Ortak dal geçmişini zorla değiştirme. Hesap parolaları, erişim anahtarları ve canlı yapılandırma bilgileri PR’a eklenmez.
