# Metin2 Origins istemci geliştirme akışı

- Her işe güncel `main` üzerinden başla. Temiz çalışma ağacında `git pull --ff-only origin main` çalıştır.
- Rutin işi ayrı dal veya PR açmadan `main` üzerinde yap. Etkilenen testleri çalıştır ve kapsamı belirgin bir commit ile normal push yap.
- Yerel değişiklik veya ayrışmış geçmiş güncellemeyi engelliyorsa çalışmayı koru. Force-push yapma ve dal silme.
- Push sonrası ilgili CI sonucunu doğrula. Bir kaynak commit’i canlı dağıtım izni vermez. Üretim, DNS ve patcher yayını ayrı işletim adımlarıdır.
- Oyun verisi, erişim anahtarları veya canlı yapılandırma repoya eklenmez.
