# Metin2 Origins · Golden Age Windows istemcisini derle ve oyuna gir

Gerekenler Windows x64, Git, CMake ve Visual Studio 2022 veya Build Tools 2022. Visual Studio Installer'dan **Desktop development with C++**, MSVC v143 x64/x86 ve Windows 10 veya 11 SDK bileşenlerini kur. Launcher Windows'un .NET Framework 4.x C# derleyicisini kullanır.

```powershell
git clone https://github.com/CodeTumay/m2dev-client-source.git
cd m2dev-client-source
powershell -ExecutionPolicy Bypass -File .\Build-Client.ps1
```

İlk derleme temel M2Dev varlıklarını ve Microsoft DirectX paketini indirir. Oyun motorunu, PackMaker'ı, launcher'ı ve oyun paketlerini üretir. Kaynak ve derleme klasörleri için en az 10 GB boş alan ayır. Uzun dosya yolları sorun çıkarırsa depoyu `C:\src` gibi kısa bir dizine klonla ve `-BuildDirectory C:\m2dev-build` kullan.

Bu komutlar genel kaynak derlemesini üretir. GitHub Actions aynı kaynak çizgisini derleyip özetleri kaydeder. Golden Age oyuncu paketinin temeli ve sürüme özel entegrasyonları ayrıca hazırlanır.

## Golden Age Win32 derlemesi

Golden Age’in oynanabilir Win32 EXE’sini ve eşleşen pack dosyalarını üretmek için [ortak Win32 derleme rehberini](integrations/origins/win32/README.md) izle. Bu akış kilitli girdileri doğrular ve başka bir bilgisayarda karşılaştırabileceğin SHA-256 kaydı oluşturur.

## Golden Age deneme kopyası

1. [Yayımlanan tam Golden Age ZIP'ini](https://github.com/CodeTumay/m2dev-client-source/releases/download/client-origins-stable/Metin2-Origins-Golden-Age.zip) ayrı bir klasöre aç. Örnek dizin D:/Origins/test. Test kopyasında değişiklik yaptığın EXE ya da ilgili iki pack dosyasını değiştir.
2. Kaynak entegrasyonları için integrations/origins dizinindeki ilgili README'yi ve uygulama betiğini kullan. Python değişikliğinde güncel kök arşivini ayrı bir dizine açıp sadece ilgili dosyaları değiştir. İstemci EXE'sini etkileyen işlerde Golden Age ile uyumlu doğrulanmış native derleme girdilerini kullan.
3. Deneme kopyasını aşağıdaki komutla aç. Betik klasördeki mevcut resmi Launcher.exe'nin Golden Age bağlantı bileşenini kullanır. Güncelleme kontrolü çalıştırmaz. GitHub CLI veya token gerektirmez.

```powershell
.\integrations\origins\Start-TestClient.ps1 -GameDirectory D:/Origins/test
```

4. Kendi oyun hesabınla giriş yap ve değişikliği test et. Oyuncu sürümüne dönmek için normal launcher veya temiz bir oyuncu kurulumu kullan.

## Otomatik güncelleme

İstemcin kuruluysa [Metin2 Origins launcher dosyasını](https://github.com/CodeTumay/m2dev-client-source/releases/download/client-origins-stable/Metin2-Origins-Golden-Age-Launcher.exe) bir kez mevcut oyun klasöründeki dosyanın yerine kopyala. Sonraki açılışlarda launcher eksik veya değişmiş oyun dosyalarını kendi indirir. Dil, çözünürlük ve yerel oyun ayarları korunur.

`main` dalına gönderilen değişiklikler GitHub Actions tarafından derlenir. Oyuncu sürümü ayrı yayın adımıyla dağıtılır. Güncellemeleri oyuncuya ulaştırmak için kaynak koddan yeniden derleme gerekmez. Yayın, başlatıcıyı, oyun yürütülebilir dosyasını, DirectX DLL'lerini ve `client-overlay/assets` altındaki güncellenen paketleri yönetir. İlk tam kurulum için temel M2Dev oyun dosyaları gereklidir.

## Kullanılan kaynaklar

- Motor [M2Dev Client Source](https://github.com/d1str4ught/m2dev-client-src/tree/a7555110828182f20d0a0306aac0552142cf0039) üzerine kuruludur.
- Temel varlıklar sabitlenmiş [M2Dev Client](https://github.com/d1str4ught/m2dev-client/tree/ecef2dcdb89f5d0344677b2902ad175809b70f52) revizyonundan derlenir. `client-overlay` sunucuya uyumlu komut dosyalarını, arayüzü ve proto verilerini içerir.
- Arayüz bileşenlerinin bir kısmı [Anka2Project](https://github.com/ybeststudio/Anka2Project/tree/0a556822fc08192320a42920040d7755b0190537) kaynaklarından gelir.
- DirectX x64 çalışma zamanı [Microsoft.DXSDK.D3DX 9.29.952.8](https://www.nuget.org/packages/Microsoft.DXSDK.D3DX/9.29.952.8) paketinden alınır. Lisans ve bildirimler oyun klasörüne kopyalanır.

## Tekrarlanabilir EXE derlemesi

Windows CI, Release EXE’leri için `-ReproducibleExecutables` kullanır. Aynı Windows görüntüsünü, Visual Studio 2022 C++ ve Roslyn araçlarını, .NET Framework 4.8 referans derlemelerini ve aynı derleme yollarını kullan. Bu mod native Release PDB üretimini kapatır. Standart derleme komutu önceki hata ayıklama seçeneğini korur.

Yalnız üç EXE’yi doğrulamak için PowerShell’de `./Build-Client.ps1 -BinariesOnly -ReproducibleExecutables` çalıştır. Paket üretimi ve oyuncu dağıtımı bu komutun kapsamına girmez.
## Oyuncu patch’i ve web indirmeleri

Sıradaki TR ve EN sürüm notunu `integrations/origins/client-release-notes-origins.json` dosyasına ekle. Ayrı bir yayın klasöründe `python <istemci-deposu>/integrations/origins/publish-origins.py --dry-run` komutuyla dört çıktıyı hazırla ve doğrula. Değişen oyun EXE’si, launcher veya pack dizini için `--exe`, `--launcher` ve `--runtime-pack-dir` seçeneklerini kullan. Değişmeyen dosyalar canlı Origins manifestindeki SHA-256 değerlerinden alınır.

Aynı komutu `--dry-run` olmadan çalıştırınca launcher, tam oyun ZIP’i ve sürüm notları mevcut site adreslerinde güncellenir. Patch manifesti en son değiştirilir. Betik hazırlanan dosyaları önce yükler ve GitHub özetlerini doğrular. Önceki geçerli dosyalar aynı yayın içinde `previous-<id>-<dosya>` adıyla geri dönüş için kalır. Eski launcher köprüsü ayrı yayın kanalını kullanır.

`--output-dir` ve `--cache-dir` ile yayın çıktıları ve doğrulanmış indirmeler için yeterli boş alana sahip bir disk seçebilirsin.
