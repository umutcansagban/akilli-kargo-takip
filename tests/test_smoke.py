def test_home_page_returns_200(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Kargonuz nerede?" in response.get_data(as_text=True)


def test_login_page_has_form(client):
    response = client.get("/login")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'name="username"' in html
    assert 'name="password"' in html
