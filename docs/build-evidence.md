# Windows derleme doğrulaması

Windows CI aynı kaynak commit’ini iki ayrı runner’da derler. Temel istemci varlıkları sabit Git commit’inden alınır. DirectX arşivi derleme öncesinde SHA-256 ile doğrulanır. Her koşu kaynak commit’i, Git ağacı, derleyici ve runner bilgileriyle birlikte üretilen EXE, DLL ve paket dosyalarının boyutlarını ve özetlerini kaydeder.

`windows-build-report-a` ve `windows-build-report-b` GitHub Actions içindeki raporlardır. `windows-repeatability` iki sonucu karşılaştırır. Paketleyici şifreleme için rastgele nonce üretir. Bu yüzden aynı girdilerden başarılı iki derleme çıkması paketlerin bayt düzeyinde aynı olacağı anlamına gelmez. Rapor iki sonucu ayrı ayrı gösterir.

Sağlık kontrolü oyun ve PackMaker dosyalarının Windows x64 ikilisi olduğunu, launcher başlığını ve kök paketi doğrular. Ayrıca her dosya özeti derleme raporuna karşı okunur. Bu akış bir oyuncu sürümü yayımlamaz.
