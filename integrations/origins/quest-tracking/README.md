# Golden Age görev takibi

Karakter penceresindeki Görevler sekmesinde kategori başlığına tıklayarak bölümü açın veya kapatın. Görev satırı mevcut diyaloğu açar. Takip Et, yakındaki uygun yaratıkları işaretler ve ilerlemeyi gösterir. Ctrl+Q, en fazla dört satır gösteren kısa listeyi açıp kapatır. Görev satırının üzerine gelince beliren Göreve Git düğmesi, aynı haritada görünen uygun av hedefi veya Şehir Muhafızı yakınındaki bir noktaya Atlas rotası başlatır. Av Görevi serisi dışında kalan ama sayacı {mNNN} biçiminde bir yaratık kodu içeren görevler de o yaratığa yürür. Listedeki Liste düğmesi tüm görevleri açar.

İstemci, normal Av Görevi serisini sunucunun bildirdiği yaratık kodu ve kalan adet üzerinden takip eder. İlk Görev, Gri Alfa Kurt görevi ve tek tür hedefi doğrulanabilen Görev Kitabı görevleri de takip edilebilir. Birden fazla yaratık türü isteyen kitaplar için sunucu toplam kalan adedi bildirir. Tür başına ilerleme sağlanana kadar bu görevlerde takip düğmesi gizlenir.

## Derleme ve doğrulama

1. Görev hedefi seçimini içeren istemciyi derleyin.
2. Kök arşivi boş bir dizine açın. **python patch-quest-tracking.py pack <root>** komutuyla görev penceresini ve metinleri uygulayın. Sunucudaki av tablosu, çeviri veya görev kitabı verisi değişirse komuta güncel hunting_data.lua yolunu da vererek kataloğu yenileyin.
3. Türkçe ve İngilizce istemcide görev kategorisini, görev diyalog düğmesini, 3/10 sayacını ve son hedefin ardından işaretin kaybolmasını kontrol edin.
4. Patcher yayınına istemci EXE’si ile iki kök arşiv dosyasını birlikte ekleyin. Geri dönüşte önceki sürümün EXE’sini ve kök arşivlerini birlikte geri yükleyin.

## v84 oyuncu paketinden görev deneme paketi

v84 kök arşivini ayrı dizine açın. `python patch-quest-tracking.py update-v84 <root>` komutu karşılaştırması doğrulanan görev ve Atlas betiklerini uygular. Kök arşivinin iki çıktısını aynı Golden Age test kopyasına koyun. Göreve Git için ilgili Golden Age Win32 EXE derlemesini de aynı test kopyasına ekleyin.

## Uzak hedefler ve takip menzili

Quest hedeflerinin konumu varsa o konum önceliklidir. Aksi durumda Atlas, sunucunun gönderdiği görev aşaması ve aynı haritanın spawn kataloğunu kullanır. Fiziksel geçitle bağlı haritalarda rota sonraki haritada sürer. Hedefi henüz belirlenmemiş görevlerde düğme görev ayrıntısını açar. Görevle açılan özel geçitlerde önce görevde belirtilen giriş koşulu tamamlanır.

`generate-spawn-catalogue.py` sunucu locale dizinini, Atlas harita indeksini ve İngilizce mob adları tablosunu girdi olarak alır. Warp satırlarında koordinatlar bulunur. Çıkış `questnavigationdata.py` dosyasıdır. Açık harita listesi değiştiğinde kataloğu yeniden üretin.

Takip okları ekrana yansıtılabilen, sunucunun istemciye yüklediği hedefler üzerinde gösterilir. Sunucu görüş mesafesini ve oyun trafiğini değiştirmek gerekmez. Test istemcisi için aynı derlemeden EXE ve root pack çiftini kullanın.
