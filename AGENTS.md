# Metin2 Origins istemci geliştirme akışı

- Yeni geliştirmeden önce ortak `main` dalını `git pull --ff-only` ile güncelle. Yeni çalışma dalını güncel `main` üzerinden aç.
- Yerel değişiklik veya ayrışmış geçmiş güncellemeyi engelliyorsa mevcut çalışmayı koru ve güncelleme tamamlanana kadar eski kopya üzerinden geliştirmeye başlama.
- Kaynak değişikliklerini istemci deposuna PR ile gönder. Windows derlemesini ve `release-check` sonucunu doğrula.
- CI derleme raporu oluşturur. Oyuncu sürümü ayrı onaylı yayın adımıyla dağıtılır. Geri dönüş için önceki çalışan commit’i veya patcher sürümünü kullan.
- İnceleme, test kanıtı ve geri dönüş akışı için [geliştirici rehberini](docs/development.md) kullan.
