# Golden Age görev takibi

Karakter penceresindeki Görevler sekmesinden Tümü, Ana, Av, Biyolog, Etkinlik veya Diğer filtresini seçin. Aç düğmesi görev diyaloğunu gösterir. Takip Et, yakınlardaki eşleşen yaratıklara ok koyar ve tamamlanan hedefleri toplamla birlikte gösterir. Bırak düğmesi, görevin tamamlanması veya karakterden çıkış okları kaldırır.

İstemci, normal Av Görevi serisini sunucunun bildirdiği yaratık kodu ve kalan adet üzerinden takip eder. İlk Görev, Gri Alfa Kurt görevi ve tek tür hedefi doğrulanabilen Görev Kitabı görevleri de takip edilebilir. Birden fazla yaratık türü isteyen kitaplar için sunucu toplam kalan adedi bildirir. Tür başına ilerleme sağlanana kadar bu görevlerde takip düğmesi gizlenir.

## Derleme ve doğrulama

1. Görev hedefi seçimini içeren istemciyi derleyin.
2. Kök arşivi boş bir dizine açın. **python patch-quest-tracking.py pack <root>** komutuyla görev penceresini ve metinleri uygulayın. Sunucudaki av tablosu, çeviri veya görev kitabı verisi değişirse komuta güncel hunting_data.lua yolunu da vererek kataloğu yenileyin.
3. Türkçe ve İngilizce istemcide görev kategorisini, görev diyalog düğmesini, 3/10 sayacını ve son hedefin ardından işaretin kaybolmasını kontrol edin.
4. Patcher yayınına istemci EXE’si ile iki kök arşiv dosyasını birlikte ekleyin. Geri dönüşte önceki sürümün EXE’sini ve kök arşivlerini birlikte geri yükleyin.
