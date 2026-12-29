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

## Kurulum ve Çalıştırma
```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
flask --app run init-db
flask --app run run
```
Uygulama varsayılan olarak `http://127.0.0.1:5000` adresinde açılır. Veritabanı ilk çalıştırmada otomatik oluşturulur.

Deneme hesapları:

| Rol | Kullanıcı adı | Şifre |
|-----|---------------|-------|
| Yönetici | `admin` | `admin123` |
| Kurye | `kurye1` | `kurye123` |
| Müşteri | `musteri1` | `musteri123` |

## Testler ve Statik Analiz
```bash
pytest          # tüm testler + kod kapsamı raporu (alt sınır %85)
flake8          # PEP 8 kontrolü (satır uzunluğu 100)
```
Test paketi `tests/` klasöründedir:

- `test_services.py`: ücret, mesafe (Haversine), durum geçişi ve rota sıralama birim testleri
- `test_auth.py`: giriş, çıkış, oturum ve güvenli yönlendirme testleri
- `test_permissions.py`: rol bazlı erişim matrisi ve gönderi sahipliği kontrolleri
- `test_admin.py`: yönetim paneli, kurye atama, personel ve tarife entegrasyon testleri
- `test_shipment_flow.py`: oluşturma → atama → dağıtım → teslim akışı ve API uç noktaları
- `test_create_shipment.py`, `test_tracking_pages.py`, `test_smoke.py`: sayfa ve harita testleri

Kapsam ayarları `.coveragerc`, pytest ayarları `pytest.ini`, flake8 ayarları `.flake8` dosyasındadır.
