"""POST isteklerinin gerçek tarayıcı üzerinden uçtan uca testleri."""
from playwright.sync_api import expect


def click_and_get_post(page, button, path):
    with page.expect_response(
        lambda r: r.request.method == "POST" and r.url.endswith(path)
    ) as info:
        button.click()
    return info.value


def assign_courier(page, login, shipment):
    login("admin")
    page.goto("/admin/")
    page.get_by_label("Kurye", exact=True).select_option(label="kurye1")
    return click_and_get_post(
        page, page.get_by_role("button", name="Ata", exact=True),
        f"/shipments/{shipment['id']}/assign",
    )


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


def test_assign_and_deliver(page, login, create_shipment, query):
    shipment = create_shipment()

    assert assign_courier(page, login, shipment).status == 302
    expect(page.locator(".flash-success")).to_contain_text("kurye1 kuryesine atandı")

    login("courier")
    page.goto("/courier")
    advance_path = f"/shipments/{shipment['id']}/advance"

    click_and_get_post(page, page.get_by_role("button", name="Dağıtıma Çıkar"), advance_path)
    expect(page.locator(".flash-success")).to_contain_text("Dağıtımda")

    click_and_get_post(page, page.get_by_role("button", name="Teslim Edildi"), advance_path)
    expect(page.locator(".flash-success")).to_contain_text("Teslim Edildi")

    saved = query("SELECT status FROM shipments WHERE id = ?", shipment["id"])
    assert saved["status"] == "Teslim Edildi"


def test_courier_location_update(page, login, query):
    login("courier")
    page.goto("/courier")
    expect(page.locator("#route-list")).to_contain_text("Dağıtımda gönderi yok.")

    with page.expect_response("**/api/courier/location") as info:
        page.locator("#courier-map").click(position={"x": 120, "y": 120})

    assert info.value.status == 200
    sent = info.value.json()
    expect(page.locator("#location-status")).to_contain_text("Konum güncellendi")
    saved = query("SELECT current_lat, current_lng FROM users WHERE username = 'kurye1'")
    assert saved == {"current_lat": sent["lat"], "current_lng": sent["lng"]}


def test_add_courier_account(page, login, query):
    login("admin")
    page.goto("/admin/staff")
    page.get_by_label("Kullanıcı Adı").fill("kurye2")
    page.get_by_label("Şifre").fill("kurye456")
    page.get_by_label("Rol").select_option("courier")
    response = click_and_get_post(
        page, page.get_by_role("button", name="Hesap Oluştur"), "/admin/staff"
    )

    assert response.status == 302
    expect(page.get_by_role("cell", name="kurye2")).to_be_visible()
    assert query("SELECT role FROM users WHERE username = 'kurye2'")["role"] == "courier"


def test_update_tariff(page, login, query):
    login("admin")
    page.goto("/admin/tariff")
    page.get_by_label("Açılış ücreti (TL)").fill("75")
    response = click_and_get_post(
        page, page.get_by_role("button", name="Kaydet"), "/admin/tariff"
    )

    assert response.status == 302
    expect(page.get_by_label("Açılış ücreti (TL)")).to_have_value("75.00")
    assert query("SELECT base_fee FROM tariff")["base_fee"] == 75


def test_customer_cannot_post_to_admin(page, login, query):
    login("customer")
    response = page.request.post("/admin/tariff", form={
        "base_fee": "1", "per_kg": "1", "per_km": "1",
    })

    assert response.status == 403
    assert query("SELECT base_fee FROM tariff")["base_fee"] == 50
