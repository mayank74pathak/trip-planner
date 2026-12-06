import pytest

from tests.conftest import days_from_today, register_and_login, valid_trip

# ---------------- create ----------------

def test_create_trip(client, auth_headers):
    response = client.post("/trips/", json=valid_trip(), headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["destination"] == "Goa"
    assert body["travelers"] == 2
    assert body["budget"] == 30000


def test_create_trip_trims_destination(client, auth_headers):
    response = client.post(
        "/trips/", json=valid_trip(destination="  Goa  "), headers=auth_headers
    )

    assert response.json()["destination"] == "Goa"


def test_one_day_trip_is_allowed(client, auth_headers):
    response = client.post(
        "/trips/",
        json=valid_trip(start_date=days_from_today(30), end_date=days_from_today(30)),
        headers=auth_headers,
    )

    assert response.status_code == 201


def test_thirty_day_trip_is_allowed(client, auth_headers):
    response = client.post(
        "/trips/",
        json=valid_trip(start_date=days_from_today(30), end_date=days_from_today(59)),
        headers=auth_headers,
    )

    assert response.status_code == 201


# One test function, run once for each bad input below
@pytest.mark.parametrize(
    "changes",
    [
        {"end_date": days_from_today(25)},    # ends before it starts
        {"end_date": days_from_today(60)},    # 31 days, over the limit
        {"start_date": days_from_today(-1),
         "end_date": days_from_today(2)},     # starts yesterday
        {"travelers": 0},
        {"travelers": 51},
        {"budget": 0},
        {"budget": -5},
        {"destination": "   "},
        {"destination": "x" * 101},
        {"start_date": "not-a-date"},
    ],
    ids=[
        "end-before-start", "over-30-days", "starts-in-past", "0-travelers", "51-travelers",
        "zero-budget", "negative-budget", "blank-destination",
        "destination-too-long", "invalid-date",
    ],
)
def test_create_trip_rejects_invalid_input(client, auth_headers, changes):
    response = client.post("/trips/", json=valid_trip(**changes), headers=auth_headers)

    assert response.status_code == 422


# ---------------- read ----------------

def test_list_trips_returns_only_my_trips(client, auth_headers, trip):
    other = register_and_login(client, email="other@example.com")
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}
    client.post("/trips/", json=valid_trip(destination="Delhi"), headers=other_headers)

    response = client.get("/trips/", headers=auth_headers)

    assert response.status_code == 200
    assert [t["destination"] for t in response.json()] == ["Goa"]


def test_get_trip(client, auth_headers, trip):
    response = client.get(f"/trips/{trip['id']}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["id"] == trip["id"]


def test_get_missing_trip_returns_404(client, auth_headers):
    response = client.get("/trips/99999", headers=auth_headers)

    assert response.status_code == 404


def test_cannot_see_another_users_trip(client, trip):
    other = register_and_login(client, email="other@example.com")
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    response = client.get(f"/trips/{trip['id']}", headers=other_headers)

    # 404, not 403, so other users can't even tell the trip exists
    assert response.status_code == 404


# ---------------- update ----------------

def test_partial_update(client, auth_headers, trip):
    response = client.put(f"/trips/{trip['id']}", json={"travelers": 4}, headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["travelers"] == 4
    assert response.json()["destination"] == "Goa"  # unchanged


def test_update_rejects_end_date_before_saved_start_date(client, auth_headers, trip):
    # The trip starts 30 days from now; only end_date is sent
    response = client.put(
        f"/trips/{trip['id']}", json={"end_date": days_from_today(10)}, headers=auth_headers
    )

    assert response.status_code == 422


def test_update_rejects_start_date_in_past(client, auth_headers, trip):
    response = client.put(
        f"/trips/{trip['id']}", json={"start_date": days_from_today(-1)}, headers=auth_headers
    )

    assert response.status_code == 422
    assert "past" in response.json()["detail"]


def test_can_edit_trip_that_already_started(client, auth_headers, trip, db_session):
    from datetime import date, timedelta

    from app.models.trip import Trip

    # Pretend the trip started 2 days ago (put it straight into the database)
    saved = db_session.get(Trip, trip["id"])
    saved.start_date = date.today() - timedelta(days=2)
    saved.end_date = date.today() + timedelta(days=1)
    db_session.commit()

    # The Edit form sends every field, including the unchanged start date
    body = {
        "destination": "Goa",
        "start_date": saved.start_date.isoformat(),
        "end_date": saved.end_date.isoformat(),
        "travelers": 5,
        "budget": 30000,
    }
    response = client.put(f"/trips/{trip['id']}", json=body, headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["travelers"] == 5


def test_trip_starting_today_is_allowed(client, auth_headers):
    response = client.post(
        "/trips/",
        json=valid_trip(start_date=days_from_today(0), end_date=days_from_today(2)),
        headers=auth_headers,
    )

    assert response.status_code == 201


def test_update_rejects_invalid_travelers(client, auth_headers, trip):
    response = client.put(f"/trips/{trip['id']}", json={"travelers": 0}, headers=auth_headers)

    assert response.status_code == 422


def test_update_ignores_null_values(client, auth_headers, trip):
    response = client.put(
        f"/trips/{trip['id']}", json={"travelers": None}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["travelers"] == 2


def test_cannot_update_another_users_trip(client, trip):
    other = register_and_login(client, email="other@example.com")
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    response = client.put(f"/trips/{trip['id']}", json={"travelers": 9}, headers=other_headers)

    assert response.status_code == 404


# ---------------- delete ----------------

def test_delete_trip(client, auth_headers, trip):
    response = client.delete(f"/trips/{trip['id']}", headers=auth_headers)

    assert response.status_code == 200
    assert client.get(f"/trips/{trip['id']}", headers=auth_headers).status_code == 404


def test_cannot_delete_another_users_trip(client, auth_headers, trip):
    other = register_and_login(client, email="other@example.com")
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    response = client.delete(f"/trips/{trip['id']}", headers=other_headers)

    assert response.status_code == 404
    assert client.get(f"/trips/{trip['id']}", headers=auth_headers).status_code == 200
