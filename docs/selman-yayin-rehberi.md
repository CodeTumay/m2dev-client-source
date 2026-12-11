# Selman için Metin2 Origins geliştirme ve canlı yayın rehberi

11 Aralık 2026 · Golden Age

**Geliştirmenin ortak dalı üç depoda da `main`.** Selman her işe güncel kaynakla başlar, değişikliği test eder, doğrudan `main` dalına push eder ve kendi commit’inin GitHub Actions sonucunu kontrol eder. Oyuncuya yayın için işin türüne göre aşağıdaki dağıtım adımı da tamamlanır.

| İş | GitHub deposu | Canlıya geçiş |
| --- | --- | --- |
| Otopack, patcher, launcher ve Windows oyun EXE’si | [İstemci](https://github.com/CodeTumay/m2dev-client-source) | Origins yayın betiği. Launcher, tam ZIP, sürüm notları ve oyuncu manifesti birlikte güncellenir. |
| Pack, Python arayüzü, dil dosyaları ve istemci varlıkları | [İstemci](https://github.com/CodeTumay/m2dev-client-source) | Güncel temel paket üzerine yeniden paketle ve aynı yayın betiğine `--runtime-pack-dir` ver. |
| Game/DB, harita, görev, mob, drop ve oyun SQL’i | [Sunucu](https://github.com/CodeTumay/metin2-origins-server) | Test edilmiş dosya veya SQL geçişi FreeBSD’de `metin2_origins` servisine uygulanır. |
| Site, PHP, oyuncu paneli ve web Nesne Market | [Web](https://github.com/CodeTumay/metin2-origins-web) | PHP origin dağıtımı. Pages statik sayfası veya Worker değişirse Cloudflare Pages yayını da gerekir. |

## 1. Her işte önce güncel `main`

İşi etkileyen her depoda çalıştır:

```bash
git status --short --branch
git switch main
git pull --ff-only origin main
```

İlgili dosyaları değiştir ve test et. Yalnız bu dosyaları commit et, `git push origin main` çalıştır. Push reddedilirse uzak değişiklikleri incele, kendi gönderilmemiş commit’lerini güncel `origin/main` üzerine taşı ve testleri tekrarla. Rutin iş akışı doğrudan `main` üzerinden yürür.

Selman’ın kendi GitHub hesabı `selmancn`. İstemci deposuna yazabiliyor. Sunucu ve web depolarındaki `write` davetleri kabul bekliyor. Davetlerden sonra bu iki depoda da aynı akış geçerli. FreeBSD, MariaDB, Cloudflare Pages ve GitHub Release işlemleri ilgili yayın yetkisiyle yapılır. Selman bu erişimlerden birine sahip değilse tam commit SHA’sını, CI bağlantısını, testi ve hazır çıktıları yayın sorumlusuna verir.

## 2. Otopack, launcher ve Windows oyun EXE’si

1. Launcher değişiyorsa ilgili kaynaklar `integrations/origins/` altında. `integrations\origins\build-launcher.cmd` ile oyuncu launcher’ını derle. Oyun EXE’si değişiyorsa Golden Age uyumlu Windows derlemesinden `Metin2_Release.exe` hazırla. Genel Windows CI derlemesi kaynak denetimini yapar. Oyuncuya gönderilecek dosya ayrıca mevcut Golden Age istemcisiyle test edilir.
2. Oyuncuya çıkacak patch için `integrations/origins/client-release-notes-origins.json` dosyasına sıradaki numarayla bir TR ve EN sürüm notu ekle. Yayın manifesti v75 ise sıradaki numara 76’dır. Başlık ve açıklamaların iki dilde dolu olmasını, son 20 yayın notunun kesintisiz sıralanmasını sağla. Normal kaynak commit’lerinde patch numarası tüketilmez.
3. Çıktıları test et, sürüm notlarını kaynakla birlikte `main` dalına push et ve ilgili CI’ın geçtiğini doğrula. Özellikle temiz kurulum, önceki sürümden yükseltme ve Golden Age girişi test edilir.
4. Aşağıdaki yayın komutuyla prova üret. Yetkili kişi aynı komutu `--dry-run` olmadan çalıştırınca `client-origins-stable` kanalı, sitedeki launcher ve tam ZIP birlikte güncellenir. Betik oyuncu manifestini en son değiştirir. Eski launcher köprüsü ayrı uyumluluk kanalında çalışır.

PowerShell örneğindeki `D:\Origins\client` ve `D:\Origins\release` yollarını kendi test klasörlerinle değiştir.

```powershell
$publisher = 'D:\Origins\client\integrations\origins\publish-origins.py'
$releaseArgs = @('--output-dir', 'D:\Origins\release\candidate', '--cache-dir', 'D:\Origins\release\cache')

# Yalnız değişen bileşenleri ekle.
# $releaseArgs += @('--launcher', 'D:\Origins\release\build\Launcher.exe')
# $releaseArgs += @('--exe', 'D:\Origins\release\build\Metin2_Release.exe')
# $releaseArgs += @('--runtime-pack-dir', 'D:\Origins\release\build\pack')

python $publisher @releaseArgs --dry-run
```

Prova ve oyun testi geçtikten sonra yayın komutu `python $publisher @releaseArgs`. Python 3.11 veya üzeri ile `gh` CLI kullanılır. Yayın yapan hesap Origins Release’e varlık yükleyebilmelidir. Yayından sonra site bağlantılarından indirilen ZIP’in iç manifestini, launcher’ın gösterdiği sürümü ve oyuna girişi doğrula. Yeni patch için Cloudflare’ı her seferinde yeniden yayımlamak gerekmez. Portalın sabit indirme adresleri GitHub’daki güncel dosyaları sunar. [Canlı patch manifesti](https://github.com/CodeTumay/m2dev-client-source/releases/download/client-origins-stable/client-update-origins.json) · [Oyuncu portalı](https://metin2origins.online/)

## 3. Pack değişikliği

1. İstemci deposunda ilgili Python, arayüz, TR/EN veya varlık kaynağını düzelt. Güncel oyuncu pack’inin ayrı bir kopyasında ilgili `.index` ve `.data` çiftini üret. Temiz kurulum ile mevcut kurulum üzerine uygulamayı ayrı ayrı dene.
2. `--runtime-pack-dir` ile betiğe, canlı manifestte geçen **bütün pack dosyalarını** içeren bir çalışma klasörü ver. `pack/Index` ve mevcut paket çiftlerinin her biri klasörde bulunmalı. Değişen dosyaların SHA-256 değerleri manifestte güncellenir. Canlı manifestte yeni bir pack yolu açılacaksa önce pack kaydını ve `Index` ilişkisini sürüm adayı üzerinde doğrula. Mevcut yayın betiği yalnız manifestte kayıtlı yolları günceller.
3. Oyuncuya gidecek patch için TR/EN sürüm notunu, ilgili kaynak commit’ini ve test edilen pack yolunu kaydet. Bölüm 2’deki prova ve yayın komutunu uygula. Paketler tam ZIP’e de otomatik girer.

## 4. Oyun sunucusu ve SQL

1. Sunucu deposundaki değişikliği `main` dalına gönder. Yayın sorumlusu tam commit’i FreeBSD’de ayrı bir hazırlık dizinine alır. Game/DB kodu gerekiyorsa mevcut 32 bit derleme girdileriyle `gmake` kullanılır. Quest değişikliğinde ilgili görev derleyicisi `qc` ile çıktıyı üret. Harita, drop, item veya mob değişikliğinde etkilenen çalışma zamanı dosyalarını belirle.
2. Etkilenen canlı ikilileri, yapılandırmayı ve gerekiyorsa SQL şemasını yedekle. SQL geçişi varsa ilgili `metin2_origins_*` şemalarına ait komutları test et ve geri dönüş yolunu yaz. Yayın sorumlusu yalnız test edilen ikilileri ve verileri `/usr/local/metin2-origins` altında uygular. İhtiyaç halinde kontrollü durdurma ve başlatma için `service metin2_origins stop`, `service metin2_origins start` ve `service metin2_origins status` kullanılır.
3. Canlıda auth, DB ve kanalları kontrol et. Karakterle giriş yap, haritaya gir ve etkilenen işlevi dene. İstemci tarafı da değişiyorsa iki sürümün uyumluluğunu önceden test et. Geriye uyumlu sunucu değişikliği önce çıkabilir. Birbirini gerektiren sürümleri aynı bakım aralığında yayımla.

## 5. Web sitesi ve Cloudflare Pages

1. PHP, panel, site veya web Nesne Market değişikliğini web deposuna gönder. Kayıt ve giriş değiştiyse oturumu test et. Market değiştiyse oyun içinden açılışı ve etkilenen işlemi kontrol et. Satın alma akışında bir tahsilat ve bir teslimat oluştuğunu doğrula.
2. PHP değişikliğini yetkili yayın sorumlusu canlı PHP origin’e uygular. Site ana sayfasının anonim HTML’i veya Worker değiştiyse `cloudflare/pages/_worker.js` kaynağı ve Pages paketiyle aynı değişikliği Cloudflare önizlemesinde doğrular, sonra üretime alır. Önceki dağıtım kimliğini geri dönüş için kaydeder. `metin2origins.online` ana sayfasını çerez ve sorgu parametresi olmadan kontrol eder. [Web yayın akışı](https://github.com/CodeTumay/metin2-origins-web/blob/main/docs/release-workflow.md)
3. Normal bir oyuncu patch’i için site adresleri aynı kalır. Yayın betiği iki indirme dosyasını günceller. Sayfa metni, düğmeler, formlar, Worker veya indirme adresi değişirse ayrıca web yayını gerekir.

## Teslim kaydında bulunacak bilgiler

- Etkilenen depo ve tam commit SHA’sı, geçen GitHub Actions çalıştırması, test edilen dosya ve SHA-256 değeri.
- Canlıya geçecek bileşenler, gerekiyorsa SQL dosyası ve yayın sırası.
- Oyunda veya sitede doğrulanacak adım ve önceki çalışan sürüme dönüş yöntemi.

İş ancak ilgili dağıtımda görünür ve canlı kontrol geçer duruma geldiğinde tamamlanır. GitHub erişim bilgileri, FreeBSD anahtarları ve veritabanı parolaları commit veya test raporuna eklenmez. [Bu deponun yayın akışı](release-workflow.md)
