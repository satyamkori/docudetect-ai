from app.core.security import sanitize_filename


def test_sanitize_filename_prevents_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("..\\..\\evil.pdf") == "evil.pdf"
    assert sanitize_filename("my report (final).pdf") == "my_report_final_.pdf"


def test_register_login_and_me(client):
    reg = client.post(
        "/api/auth/register",
        json={"email": "analyst1@example.com", "full_name": "Analyst One", "password": "StrongPassword123"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "analyst1@example.com"

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "analyst1@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401
