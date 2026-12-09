# Akıllı Kargo Takip 

Yazılım Kalite ve Güvence Testi dersi final projesi kapsamında Python Flask, SQLite, Leaflet.js ve pytest kullanılarak geliştirilen rol tabanlı ve harita destekli kargo takip sistemidir.

## Ekip ve Görev Dağılımı
- **Umut Can ŞAĞBAN:** Backend mimarisi, SQLite veritabanı işlemleri, rol bazlı yetkilendirme, iş kuralları ve canlı konum API'leri
- **Kerem ENGÜR:** Jinja2 arayüz şablonları, Leaflet.js etkileşimli harita entegrasyonu, pytest test paketi ve statik kod analizi

## Kullanıcı Rolleri
- **Ziyaretçi (`guest`):** Takip numarası ile kargo durumu ve son konum sorgulama
- **Müşteri (`customer`):** Haritadan nokta seçerek kargo oluşturma, kendi gönderilerini izleme, canlı kurye takibi ve hazırlık aşamasında iptal
- **Kurye (`courier`):** Atanan gönderilerin teslimat rotasını görüntüleme, anlık konum güncelleme ve durum ilerletme
- **Yönetici (`admin`):** Kurye atama, personel hesabı açma ve ücret tarifesi yönetimi