# Origins oyun içi Nesne Market WebView2

Bu entegrasyon `client-origins-stable` kanalında kullanılan Metin2 Origins Win32 istemcisi ve `root.index`/ `root.data` arşivleri içindir. Değişiklikler oyun içi market komutunu ve sunucunun imzaladığı giriş akışını korur. Market, oyun penceresinin içinde aynı PHP kataloğunu açar.

1. Metin2 Origins Win32 kaynak kopyasında mevcut Origins transport, dil, kayıtlı hesap, Yang limiti, proto doğrulama ve Oto Av entegrasyonlarını koru.
2. `Source Client` dizininde `git apply --check --ignore-space-change <native.patch>` çalıştır ve yamayı uygula. `MarketWebView.cpp` dosyasını aynı kaynak ağacındaki `CWebBrowser` dizinine kopyala.
3. Win32 Release derlemesine `WebView2SdkDirectory` olarak `Microsoft.Web.WebView2` NuGet paketinin `build/native` dizinini ver. Doğrulanan SDK sürümü `1.0.4370.26`. İstemci WebView2 yükleyicisini statik bağlar. Windows'ta WebView2 Evergreen Runtime gerekir.
4. Canlı sürümün çıkarılmış `root/` dizininin üstünden `market-scripts.patch` yamasını uygula ve aynı paketleyiciyle `root.index` / `root.data` dosyalarını üret.
5. `Metin2_Release.exe` ve iki kök arşivi aynı Launcher manifestinde yayımla. Önceki manifesti geri dönüş için sakla. Manifestin ve üç dosyanın indirme özetlerini doğrula.

`WebViewSmoke.cpp` dosyasını `CWebBrowser` kaynak dizininde Win32 test programı olarak derle. WebView2 yükleyici statik kitaplığı ile `version.lib`, `user32.lib`, `advapi32.lib`, `uuid.lib` ve `shlwapi.lib` dosyalarını bağla. Test canlı katalog DOM’unu, pencere ebeveynini, yeniden açılışı, boyut değişikliğini, harici adres reddini ve kapanışı doğrular.

38 numaralı WebView sürümünden sonra çıkarılmış kök arşivine responsive-window.patch uygulanır. WebView çerçevesi oyun alanının %80 genişliğini ve %70 yüksekliğini kullanır. En büyük çerçeve 1280×960 pikseldir. Bu değişiklik yalnız kök arşivini yeniler.

## Mevcut Win32 sürümünü derleme

Native yamadan sonra win32-link.py dosyasını Source Client dizinini argüman vererek çalıştır. Resmi SDK paketinin build/native yolunu MSBuild’e WebView2SdkDirectory olarak ver ve x86 kitaplığını kullan. Oto Av, Koşu Ustalığı, eşya prototipi, pack doğrulama, kayıtlı hesap ve bağlantı yamalarını sürüm derlemesinde koru.
