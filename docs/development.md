# İstemci geliştirme

Windows x64 istemci, launcher, arayüz ve paket farkları bu depoda geliştirilir. C++ istemci için [src](../src), oyuna eklenen varlıklar için [client-overlay](../client-overlay), Golden Age launcher için [integrations/mt2009](../integrations/mt2009) kullanılır.

Launcher değişikliğinde izole TR/EN ayarlarını ve güncelleme davranışını test et. Ağ veya paket biçimi değişikliğinde temiz kurulumla önceki sürümden yükseltmeyi ayrı ayrı doğrula. Giriş ve oyun protokolü değişiklikleri, uygun izole Game/DB sürümüyle test edilir. Derleme için [BUILD](BUILD.md), ortak dal için [AGENTS](../AGENTS.md).

Başka bir yetkili geliştirici farkı inceler. Yeni commit geldiğinde etkilenen testleri yeniden çalıştır ve inceleme kanıtını güncelle. Kaynak ve oyuncu yayını için [yayın rehberini](DEPLOYMENT.md) kullan.
