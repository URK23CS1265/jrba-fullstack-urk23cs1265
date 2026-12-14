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
def test_6pm_is_peak():
    assert pricing.hourly_rate(400, "2026-12-14", 17) == 400
    assert pricing.hourly_rate(400, "2026-12-14", 18) == 500


def test_9pm_slot_can_be_booked():
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"


def test_gst_rounds_half_up():
    assert pricing.quote(300, "2026-12-14", 19, 1)["gst"] == 68   # 67.5
    assert pricing.quote(25, "2026-12-14", 7, 1)["gst"] == 5      # 4.5, where round() gives 4
