# Golden Age Win32 EXE ve pack derlemesi

Bu akış, Golden Age Win32 istemcisi ve onunla eşleşen tam pack dizini için kullanılır. Genel CMake x64 derlemesi ayrı bir kaynak doğrulama akışıdır.

## Girdiler

- Deponun güncel `main` dalı, Windows x64, Git ve Python 3.11 veya daha yeni bir sürüm.
- Visual Studio 2022 Build Tools, C++ x86/x64 desteği, MSVC `14.44.35207` ve Windows SDK `10.0.22621.0`. `inputs.json` derleyici, bağlayıcı ve temel pack SHA-256 değerlerini tutar.
- Ayrı iletilen `origins-win32-inputs.zip`. Arşiv kilitli Win32 kaynak temeli, gerekli harici kütüphaneler, Microsoft WebView2 SDK ve Golden Age pack aracını içerir.
- Golden Age v84 tam kurulumundan açılan ve `inputs.json` ile eşleşen `pack` dizini. V84 tam ZIP’inin SHA-256 değeri `50af5aebb5e77e1822d2f757a488d7450e0784b54b3627d41f84cfcd14c6c90f`.

Kaynak, derleme çıktısı ve oyuncu kurulumunu ayrı klasörlerde tutun.

## Derleme

```powershell
git switch main
git pull --ff-only origin main
python .\integrations\origins\win32\build.py --inputs D:\Origins\inputs\origins-win32-inputs.zip --base-pack D:\Origins\v84\pack --output D:\Origins\build\golden-age
```

Visual Studio otomatik bulunamazsa `--vs` ile Build Tools kurulum dizinini verin. `--output` boş bir dizin olmalı. Betik girdi özetlerini denetler ve Win32 Release EXE ile tam pack dizinini üretir. `win32-build.log` derleme çıktısını, `build-receipt.json` kaynak commit’ini ve dosya SHA-256 değerlerini içerir.

## Root pack değişiklikleri

PackMakerLite aynı veriyi paketlerken farklı indeks baytları üretebilir. Standart derleme, üretilen `root.data` özetini denetler ve özel girdi arşivindeki eşleşen `tools/golden-age-root.index` dosyasını kullanır.

Root içeriği değiştiğinde `--candidate-pack` ile yeni indeks ve veriyi üretin ve ikisini aynı kurulumda test edin. Kabul edilen indeksi özel girdi arşivinde `tools/golden-age-root.index` olarak değiştirin. Yeni indeks, veri ve girdi ZIP’inin SHA-256 değerlerini sırasıyla `root_index_sha256`, `root_data_sha256` ve `inputs_sha256` alanlarına yazın. Güncel ZIP’i iki geliştiriciye iletip standart derlemeyi tekrar karşılaştırın. Native EXE değişiklikleri tek başına bu adımı gerektirmez.

## Test ve ortak çalışma

1. Golden Age v84 tam kurulumunu ayrı bir test klasörüne açın. Derleme çıktısındaki `Metin2_Release.exe` ve tam `pack` dizinini bu kopyaya alın.
2. Çevrimdışı test için temiz kopyadaki `Metin2_Release.exe` dosyasını doğrudan başlatın. Dil ve giriş ekranını kontrol edin. Yerel oyun senaryolarında sunucu bağlantısı kurmadan harita ve arayüz işlevlerini doğrulayın.
3. Aynı commit ve aynı girdilerle alınan `build-receipt.json` kayıtlarında `artifacts` alanını karşılaştırın. EXE ve her pack dosyasının SHA-256 değeri eşleşmeli. Etkilenen oyun işlevlerini iki dilde test edin.
4. İlgili kaynak dosyalarını commit edin. Girdi arşivini, test kurulumunu ve derleme çıktılarını Git dışında saklayın.

Geri dönüş için test klasörünü doğrulanmış önceki EXE ve pack ile yeniden hazırlayın. Oyuncu patcher yayını ayrı bir işlemdir.

## Origins logosu

Başlatıcı, Windows simgeleri ve iki dilin giriş ekranı `integrations/origins/origins-wordmark.png` kaynak görselini kullanır. Windows simgeleri ve TGA dosyaları Pillow ile çalışan `build-origins-icons.py` betiğiyle üretilir. Locale arşivine yalnızca iki TGA dosyası yazılır. Değişiklikten sonra `--candidate-pack` ile locale indeksini ve verisini üretin. Doğrulanan indeksi `locale-origins.index` olarak saklayın ve `inputs.json` içindeki locale indeks ve veri özetlerini güncelleyin.
