# Metin2 Origins · Golden Age Windows istemcisini derle ve oyuna gir

Gerekenler Windows x64, Git, CMake ve Visual Studio 2022 veya Build Tools 2022. Visual Studio Installer'dan **Desktop development with C++**, MSVC v143 x64/x86 ve Windows 10 veya 11 SDK bileşenlerini kur. Launcher Windows'un .NET Framework 4.x C# derleyicisini kullanır.

```powershell
git clone https://github.com/CodeTumay/m2dev-client-source.git
cd m2dev-client-source
powershell -ExecutionPolicy Bypass -File .\Build-Client.ps1
Start-Process .\.build\game\Launcher.exe
```

İlk derleme temel M2Dev varlıklarını ve Microsoft DirectX paketini indirir. Oyun motorunu, PackMaker'ı, launcher'ı ve oyun paketlerini üretir. Kaynak ve derleme klasörleri için en az 10 GB boş alan ayır. Uzun dosya yolları sorun çıkarırsa depoyu `C:\src` gibi kısa bir dizine klonla ve `-BuildDirectory C:\m2dev-build` kullan.

Gerekirse launcher'da **Ayarlar** düğmesinden dil ve görüntü tercihlerini seç. **Oyunu başlat** düğmesine basıp Metin2 Origins hesabınla giriş yap. Bağlantı otomatik olarak `oyun.droopshipping.com.tr` üzerinden kurulur. Launcher oyun boyunca açık kalır.

Yeniden derlemeden önce oyunu kapat. Sonraki derlemeler `.build/game` içerisindeki `metin2.cfg` ve `locale.cfg` tercihlerini korur.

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
