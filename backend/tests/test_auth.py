from datetime import datetime, timedelta, timezone

from jose import jwt

from app import config
from tests.conftest import TEST_PASSWORD, register_and_login


def register(client, **changes):
    body = {"name": "Mayank", "email": "mayank@example.com", "password": TEST_PASSWORD}
    body.update(changes)
    return client.post("/auth/register", json=body)


# ---------------- register ----------------

def test_register_creates_user(client):
    response = register(client)

    assert response.status_code == 201
    assert "user_id" in response.json()


def test_register_rejects_duplicate_email(client):
    register(client)

    response = register(client)

    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"


def test_register_treats_email_case_as_same_account(client):
    register(client, email="mayank@example.com")

    response = register(client, email="MAYANK@Example.com")

    assert response.status_code == 400


def test_register_rejects_short_password(client):
    response = register(client, password="short")

    assert response.status_code == 422


def test_register_rejects_blank_name(client):
    response = register(client, name="   ")

    assert response.status_code == 422


def test_register_rejects_invalid_email(client):
    response = register(client, email="not-an-email")

    assert response.status_code == 422


# ---------------- login ----------------

def test_login_returns_both_tokens(client):
    tokens = register_and_login(client)

    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == config.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def test_login_rejects_wrong_password(client):
    register(client)

    response = client.post(
        "/auth/login", json={"email": "mayank@example.com", "password": "wrongpass123"}
    )

    assert response.status_code == 401


def test_login_gives_same_error_for_unknown_email(client):
    register(client)

    wrong_password = client.post(
        "/auth/login", json={"email": "mayank@example.com", "password": "wrongpass123"}
    )
    unknown_email = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "wrongpass123"}
    )

    # Identical responses, so attackers can't find out which emails exist
    assert unknown_email.status_code == wrong_password.status_code == 401
    assert unknown_email.json() == wrong_password.json()


def test_login_ignores_email_case(client):
    register(client, email="mayank@example.com")

    response = client.post(
        "/auth/login", json={"email": "Mayank@EXAMPLE.com", "password": TEST_PASSWORD}
    )

    assert response.status_code == 200


# ---------------- tokens ----------------

def test_me_returns_current_user(client, auth_headers):
    response = client.get("/auth/me", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["email"] == "mayank@example.com"
    assert "password_hash" not in response.json()


def test_protected_route_needs_token(client):
    response = client.get("/trips/")

    assert response.status_code == 401


def test_fake_token_is_rejected(client):
    response = client.get("/trips/", headers={"Authorization": "Bearer not-a-real-token"})

    assert response.status_code == 401


def test_expired_access_token_is_rejected(client, tokens):
    user_id = jwt.get_unverified_claims(tokens["access_token"])["sub"]
    expired = jwt.encode(
        {
            "sub": user_id,
            "type": "access",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        config.SECRET_KEY,
        algorithm=config.ALGORITHM,
    )

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


def test_token_signed_with_wrong_secret_is_rejected(client, tokens):
    user_id = jwt.get_unverified_claims(tokens["access_token"])["sub"]
    forged = jwt.encode(
        {
            "sub": user_id,
            "type": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "attacker-secret",
        algorithm=config.ALGORITHM,
    )

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})

    assert response.status_code == 401


def test_refresh_token_cannot_call_api(client, tokens):
    headers = {"Authorization": f"Bearer {tokens['refresh_token']}"}

    response = client.get("/trips/", headers=headers)

    assert response.status_code == 401


def test_refresh_returns_new_working_tokens(client, tokens):
    response = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 200
    new_access = response.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200


def test_access_token_cannot_be_used_to_refresh(client, tokens):
    response = client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})

    assert response.status_code == 401


def test_fake_refresh_token_is_rejected(client):
    response = client.post("/auth/refresh", json={"refresh_token": "not-a-real-token"})

    assert response.status_code == 401
