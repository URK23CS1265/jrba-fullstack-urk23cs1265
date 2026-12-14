import os

os.environ["DATABASE_PATH"] = "test_arena.db"   # tests use their own database
import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()                              # fresh tables + seed data for every test
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


# ---- my own tests below ----
# AI-assisted (Claude), checked by me: all tests below
import subprocess
import sys

def test_6pm_is_peak():
    assert pricing.hourly_rate(400, "2026-12-14", 17) == 400
    assert pricing.hourly_rate(400, "2026-12-14", 18) == 500


def test_9pm_slot_can_be_booked():
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"


def test_gst_rounds_half_up():
    assert pricing.quote(300, "2026-12-14", 19, 1)["gst"] == 68   # 67.5
    assert pricing.quote(25, "2026-12-14", 7, 1)["gst"] == 5      # 4.5, where round() gives 4


def test_courts_filter_and_inactive_court(client):
    assert client.get("/api/courts").get_json()["count"] == 5
    assert client.get("/api/courts?sport=badminton").get_json()["count"] == 2
    assert client.get("/api/courts/6").get_json() == {"error": "Court not found"}


def test_slots_and_bad_date(client):
    slots = client.get("/api/courts/1/slots?date=2026-12-12").get_json()["slots"]
    assert [s["hour"] for s in slots if not s["available"]] == [18, 19, 20]
    assert client.get("/api/courts/1/slots?date=2026-02-30").status_code == 400


def test_errors_are_json(client):
    assert client.get("/api/nothing").get_json() == {"error": "Not found"}
    assert client.delete("/api/courts").get_json() == {"error": "Method not allowed"}


def test_register_validation_and_duplicate_email(client):
    bad = client.post("/api/auth/register", json={"name": "K", "email": "bad", "password": "short"})
    assert set(bad.get_json()["details"]) == {"name", "email", "password"}
    again = {"name": "Arun", "email": "ARUN@example.com", "password": "Passw0rd1"}
    assert client.post("/api/auth/register", json=again).status_code == 409


def test_wrong_login_gives_one_message(client):
    for email in ("arun@example.com", "nobody@example.com"):
        response = login(client, email, "wrong")
        assert response.status_code == 401
        assert response.get_json() == {"error": "Invalid email or password"}


def test_server_decides_the_amount_and_blocks_clashes(client):
    login(client, "arun@example.com", "Arun@2026")
    body = {"court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2, "amount": 1}
    assert client.post("/api/bookings", json=body).get_json()["amount"] == 3068
    assert client.post("/api/bookings", json={**body, "start_hour": 19, "hours": 1}).status_code == 409


def test_text_numbers_are_rejected(client):
    login(client, "arun@example.com", "Arun@2026")
    body = {"court_id": "1", "date": "12-12-2026", "start_hour": 5, "hours": 4}
    details = client.post("/api/bookings", json=body).get_json()["details"]
    assert set(details) == {"court_id", "date", "start_hour", "hours"}


def test_admin_list_is_staff_only(client):
    url = "/api/admin/bookings?date=2026-12-12"
    assert client.get(url).status_code == 401
    login(client, "arun@example.com", "Arun@2026")
    assert client.get(url).status_code == 403
    login(client, "nandhini@aadukalam.in", "Staff@2026")
    assert "customer_name" in client.get(url).get_json()["bookings"][0]


def test_quote_endpoint_follows_the_contract(client):
    data = client.get("/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2").get_json()
    assert [line["rate"] for line in data["lines"]] == [1600, 1600]
    assert (data["subtotal"], data["gst"], data["total"]) == (3200, 576, 3776)
    closed = client.get("/api/quote?court_id=3&date=2026-12-14&start_hour=20&hours=3")
    assert closed.get_json()["details"] == {"slot": "Arena closes at 22:00"}


def test_production_refuses_the_default_secret():
    env = {**os.environ, "APP_ENV": "production", "SECRET_KEY": "dev-only-secret"}
    result = subprocess.run([sys.executable, "-c", "import app"], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and "SECRET_KEY must be set in production" in result.stderr


def test_oversized_ids_are_not_crashes(client):
    login(client, "arun@example.com", "Arun@2026")
    huge = 10**30
    assert client.get(f"/api/courts/{huge}").status_code == 404
    assert client.post(f"/api/bookings/{huge}/cancel").status_code == 404
    body = {"court_id": huge, "date": "2026-12-20", "start_hour": 10, "hours": 1}
    assert client.post("/api/bookings", json=body).status_code == 400
