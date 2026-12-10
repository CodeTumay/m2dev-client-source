# Windows derleme

Temiz kaynak kopyası, Windows x64, Git, CMake, Visual Studio 2022 C++ araçları ve Windows SDK kullan. Genel Windows istemcisi için [Build-Client.ps1](../Build-Client.ps1), Golden Age launcher doğrulaması için [build-launcher.cmd](../integrations/mt2009/build-launcher.cmd) kullanılır. Komutlar ve sabit temel varlık kaynağı [Türkçe kurulum rehberinde](../BUILD-TR.md) bulunur.

GitHub Actions, Windows derlemesinin çıktıları için bir özet raporu üretir. [Phase 6 aday akışı](https://github.com/CodeTumay/m2dev-client-source/pull/8) iki temiz koşuyu, DirectX arşivi doğrulamasını ve ek SHA-256 kayıtlarını içerir. Aday testinde iki derleme tamamlandı. Şifreli paketlerin ve bazı ikililerin özetleri farklıydı. Verilen bir paketin bütünlüğünü kendi kayıtlı özetiyle denetle.
