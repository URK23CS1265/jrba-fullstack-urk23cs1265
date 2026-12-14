# AI-assisted (Claude), checked by me
"""Integration tests: one customer's whole journey through the API."""
import os

os.environ["DATABASE_PATH"] = "test_arena.db"

import pytest

import app as arena


@pytest.fixture
def client():
    arena.init_db()
    return arena.app.test_client()


def free(client, hour):
    slots = client.get("/api/courts/3/slots?date=2026-12-16").get_json()["slots"]
    return next(s["available"] for s in slots if s["hour"] == hour)


def register(client, email):
    body = {"name": "Test Player", "email": email, "password": "Passw0rd1"}
    assert client.post("/api/auth/register", json=body).status_code == 201


def test_whole_journey(client):
    register(client, "player@example.com")
    assert client.get("/api/auth/me").get_json()["user"]["role"] == "customer"
    assert free(client, 10) and free(client, 11)

    body = {"court_id": 3, "date": "2026-12-16", "start_hour": 10, "hours": 2}
    booked = client.post("/api/bookings", json=body)
    assert booked.status_code == 201
    booking_id = booked.get_json()["id"]
    assert not free(client, 10) and not free(client, 11)

    mine = client.get("/api/bookings/mine").get_json()
    assert [b["id"] for b in mine["bookings"]] == [booking_id]

    cancelled = client.post(f"/api/bookings/{booking_id}/cancel")
    assert cancelled.get_json()["status"] == "cancelled"
    assert free(client, 10) and free(client, 11)

    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/bookings/mine").status_code == 401


def test_cannot_cancel_another_customers_booking(client):
    register(client, "first@example.com")
    body = {"court_id": 3, "date": "2026-12-16", "start_hour": 10, "hours": 1}
    booking_id = client.post("/api/bookings", json=body).get_json()["id"]

    other = arena.app.test_client()
    register(other, "second@example.com")
    response = other.post(f"/api/bookings/{booking_id}/cancel")
    assert response.status_code == 403
    assert response.get_json() == {"error": "Not your booking"}
