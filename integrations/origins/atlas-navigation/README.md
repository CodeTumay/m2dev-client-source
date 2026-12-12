# Golden Age atlas yürüyüşü

M ile mevcut haritanın atlasını açıp yürünebilir bir noktayı seçin. Karakter normal hareket hızıyla çarpışma verisine göre belirlenen rotayı izler. Hazır atlas görseli bulunmayan haritalarda yürünebilir arazinin basit görünümü kullanılır.

Kalan rota Atlas üzerinde çizgi, oyun zemininin üzerinde küçük yön okları olarak gösterilir. Atlas yürüyüşü sırasında karakter yaratıkların içinden geçebilir. Kapılar, Metin taşları ve harita engelleri mevcut çarpışma kurallarını kullanır.

Hedefler etkin harita içinde çözülür. Atlas yürüyüşü portal kullanmaz. Karakter veya harita değiştiğinde rota sıfırlanır. Dünya sahnesine tıklamak, hareket tuşları, saldırı tuşu ve Esc yürüyüşü iptal eder. Oto Av etkinse atlas yürüyüşü başlatılamaz.

Atlas çizimi mevcut olmayan haritalarda önizleme, yüklü haritanın `attr.atr` parçalarından üretilir. Harita 90 (`metin_icedungeon`) mevcut Windows istemcisinde `MapProperty.txt` bulunmadığı için yüklenmez. İstemciye bu haritanın özgün dosyaları eklendiğinde Atlas yürüyüşü de aynı veri kaynağını kullanır.

At üstünde Atlas her rota parçasında bineği hedefe çevirir. Hızlı adımda geçilen dönüş noktasından sonra rota yeniden hesaplanır. İlerleme durursa aynı hedef için en fazla iki kez yeni rota denenir.

## İstemci derlemesi

1. Golden Age uyumlu istemci kaynaklarını ve mevcut kök arşivini kullanın.
2. `python patch-atlas-navigation.py native "Source Client"` komutuyla yerel bağlantıları uygulayın ve Win32 Release istemcisini derleyin.
3. Mevcut kök arşivini yeni bir dizine açın. `python patch-atlas-navigation.py pack "root"` komutuyla Python değişikliklerini uygulayıp arşivi yeniden paketleyin.
4. Başlatıcı güncellemesine oyun EXE’sini, `pack/root.index` ve `pack/root.data` dosyalarını birlikte koyun.

`test-route.cpp` doğrudan yolları, duvar çevresinden geçişi, ulaşılamayan hedefleri, çapraz köşeleri ve dar zindan koridorunu kontrol eder. Yayın öncesinde istemci kopyasında normal hareket ve Atlas yürüyüşünü aynı yaratık grubunda karşılaştırın. Yol çizgisinin ve zemin oklarının varışta kaybolduğunu doğrulayın. Geri dönüşte önceki sürümün EXE ve kök arşivini aynı yama ile geri yükleyin.
