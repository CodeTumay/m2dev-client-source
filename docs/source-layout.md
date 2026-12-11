# Metin2 Origins · Golden Age istemci kaynakları

| Dizin | İçerik |
| --- | --- |
| [src](../src) | Windows oyun istemcisi ve paketleme kaynakları |
| [integrations/mt2009](../integrations/mt2009) | Golden Age launcher, güncelleme istemcisi ve entegre araçlar |
| [launcher](../launcher) | Genel M2Dev derleme akışıyla üretilen launcher kaynakları |
| [client-overlay](../client-overlay) | Derleme sırasında temel istemciye eklenen oyun verileri ve arayüz |
| [extern](../extern) ve [vendor](../vendor) | Derleme girdileri ve üçüncü taraf kodu |
| [scripts](../scripts) | Kaynak doğrulama ve yayın öncesi kontroller |

Tam Windows derlemesi [Build-Client.ps1](../Build-Client.ps1) üzerinden çalışır. Launcher ve sürüm notları doğrulamasını Windows’ta `pwsh -File scripts/Test-ClientSource.ps1` ile çalıştırabilirsin. Oyuncu yayını [yayın akışındaki](release-workflow.md) ayrı adımdır.

Ekranlarda oyun adı **Metin2 Origins**, sunucu adı **Golden Age**. Paket klasörleri, GitHub yayın etiketleri, protokol adları ve bağımlılık kaynak adları ilgili araçların beklediği değerleri kullanır.
