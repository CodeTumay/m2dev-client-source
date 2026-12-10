# İstemci yayın ve geri dönüş

Kaynak PR’ı birleştirildikten sonra [yayın akışını](release-workflow.md) izle. Test edilen commit’in başarılı koşusunu, sürüm numarasını ve her paketin SHA-256 özetini kaydet. Temiz kurulum, önceki sürümden güncelleme ve bağlantısı değişen işlev için test kanıtını bağla.

Yayın öncesinde çalışan stable manifesti, referans ettiği varlıkları ve dağıtım kayıtlarını erişim kontrollü konuma al. Var olan launcher aynı URL’leri beklediği için dosya adları ve manifest şeması uyumlu kalmalı. Ayrı yayın onayı alındıktan sonra yalnızca test edilen çıktıları kullan.

Geri dönüş gerektiğinde önceki manifestin işaret ettiği bütün dosyaların mevcut ve SHA-256 değerlerinin doğru olduğunu doğrula. Önce izole kurulumda çalıştır. Onaylanan geri dönüşte eski manifest ile eşleşen varlıkları birlikte geri yükle ve launcher’ın önceki dosyalara döndüğünü doğrula.
