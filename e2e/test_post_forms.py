"""POST isteklerinin gerçek tarayıcı üzerinden uçtan uca testleri."""
from playwright.sync_api import expect


def click_and_get_post(page, button, path):
    with page.expect_response(
        lambda r: r.request.method == "POST" and r.url.endswith(path)
    ) as info:
        button.click()
    return info.value


def test_login_and_logout(page, login):
    login("customer")
    expect(page.locator(".flash-success")).to_contain_text("Hoş geldin, musteri1")

    response = click_and_get_post(
        page, page.get_by_role("button", name="Çıkış Yap"), "/logout"
    )
    assert response.status == 302
    expect(page.get_by_role("link", name="Giriş Yap")).to_be_visible()


def test_login_with_wrong_password(page):
    page.goto("/login")
    page.get_by_label("Kullanıcı Adı").fill("musteri1")
    page.get_by_label("Şifre").fill("yanlis-sifre")
    page.get_by_role("main").get_by_role("button", name="Giriş Yap").click()

    expect(page.locator(".flash-error")).to_contain_text("Kullanıcı adı veya şifre hatalı")
    expect(page.get_by_label("Kullanıcı Adı")).to_have_value("musteri1")


def test_create_shipment_from_map(page, create_shipment):
    shipment = create_shipment()

    assert shipment["status"] == "Hazırlanıyor"
    assert shipment["weight_kg"] == 2.5
    assert shipment["price"] > 0
    expect(page.locator(".flash-success")).to_contain_text(shipment["tracking_no"])
    expect(page.get_by_role("cell", name=shipment["tracking_no"])).to_be_visible()


def test_create_shipment_requires_map_point(page, login, query):
    login("customer")
    page.goto("/shipments/new")
    page.get_by_label("Gönderici Adı").fill("Kerem Engür")
    page.get_by_label("Alıcı Adı").fill("Umut Can Şağban")
    page.get_by_label("Teslimat Adresi").fill("Kadıköy, İstanbul")
    page.get_by_label("Ağırlık (kg)").fill("2.5")

    messages = []

    def accept(dialog):
        messages.append(dialog.message)
        dialog.accept()

    page.on("dialog", accept)
    page.get_by_role("button", name="Gönderiyi Oluştur").click()

    assert messages == ["Lütfen haritadan bir teslimat noktası seçin."]
    assert query("SELECT COUNT(*) AS total FROM shipments")["total"] == 0


def test_cancel_shipment(page, create_shipment, query):
    shipment = create_shipment()
    page.on("dialog", lambda dialog: dialog.accept())

    response = click_and_get_post(
        page, page.get_by_role("button", name="İptal Et"),
        f"/shipments/{shipment['id']}/cancel",
    )

    assert response.status == 302
    expect(page.locator(".flash-info")).to_contain_text("iptal edildi")
    saved = query("SELECT status FROM shipments WHERE id = ?", shipment["id"])
    assert saved["status"] == "İptal Edildi"
