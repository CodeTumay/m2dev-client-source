# Golden Age yayın akışı

1. Yerel `main` dalını `git pull --ff-only origin main` ile güncelle. İlgili testleri çalıştır, normal push ile doğrudan `main` dalına gönder ve CI sonucunu doğrula.
2. Birleştirme sonrası GitHub Actions üzerindeki Release verification akışının aynı commit için başarılı olmasını bekleyin. Test ortamına gönderilen paketi veya ikiliyi kaynağından derleyin.
3. Oyun istemcisinde otomatik güncelleme, giriş ve etkilenen işlevi kontrol edin. Game/DB için FreeBSD derlemesi ve ayrı test servisi, web için oturum ve değişen işlev testi gerekir. GitHub kontrolü bu testlerin yerine geçmez.
4. Yayın işini başarıyla test edilen dosyaları gösteren bir JSON belgesiyle çalıştırın. Örnek alanlar commit, smoke ve artifacts. artifacts anahtarları dosya yolları, değerleri SHA-256 özetleridir.

    python scripts/release-gate.py --repo CodeTumay/m2dev-client-source --branch main --receipt TEST-RECEIPT.json -- YAYIN_KOMUTU

Yayın komutu test edilmiş dosyaları kullanmalıdır. Yayın öncesi yedek, gerekli SQL geçişleri ve önceki sürüme dönüş yolunu hazırlayın. Yönetici parolaları, SSH anahtarları, oyuncu verileri ve canlı yapılandırma repoya eklenmez. Üretim anahtarları ve dağıtım yetkisi üretim sorumlusunda kalır.

## Geliştirici rehberi

Otopack, istemci pack’i, oyun sunucusu ve portal için [Selman yayın rehberini](selman-yayin-rehberi.md) kullanın.
