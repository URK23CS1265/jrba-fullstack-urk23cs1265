"""Aadukalam Sports Arena - booking API (Flask + sqlite3, no ORM)."""
import os
import re
import sqlite3
from contextlib import closing
from datetime import date

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ENV = "development"
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")

# test accounts from the assignment brief
SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",  # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

app = Flask(__name__)
app.json.sort_keys = False


def get_db():
    con = sqlite3.connect(DATABASE_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


# AI-assisted (Claude), checked by me
def init_db():
    with closing(get_db()) as con, con:
        for name in ("schema.sql", "seed.sql"):
            with open(os.path.join(BASE_DIR, name), encoding="utf-8") as f:
                con.executescript(f.read())
        for email, password in SEED_PASSWORDS.items():
            con.execute("UPDATE users SET password_hash = ? WHERE email = ?",
                        (generate_password_hash(password), email))


def error(message, status):
    return jsonify(error=message), status


def invalid(details):
    return jsonify(error="Validation failed", details=details), 400


def is_date(value):
    """True only for a real date written exactly as YYYY-MM-DD."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def find_court(con, court_id):
    """The court as a dict, or None if it does not exist or is not active."""
    row = con.execute(
        "SELECT id, name, sport, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    return dict(row) if row else None


@app.get("/api/health")
def health():
    return jsonify(status="ok", env=APP_ENV)


# AI-assisted (Claude), checked by me
@app.get("/api/courts")
def list_courts():
    sport = request.args.get("sport") or None
    with closing(get_db()) as con:
        courts = [dict(r) for r in con.execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 AND (? IS NULL OR lower(sport) = lower(?)) ORDER BY id",
            (sport, sport),
        )]
    return jsonify(count=len(courts), courts=courts)


@app.get("/api/courts/<int:court_id>")
def get_court(court_id):
    with closing(get_db()) as con:
        court = find_court(con, court_id)
    return jsonify(court) if court else error("Court not found", 404)


# AI-assisted (Claude), checked by me
@app.get("/api/courts/<int:court_id>/slots")
def slots(court_id):
    play_date = request.args.get("date")
    with closing(get_db()) as con:
        if not find_court(con, court_id):
            return error("Court not found", 404)
        if not is_date(play_date):
            return invalid({"date": "Must be a real date as YYYY-MM-DD"})
        booked = set()
        for row in con.execute(
            "SELECT start_hour, hours FROM bookings "
            "WHERE court_id = ? AND play_date = ? AND status = 'booked'",
            (court_id, play_date),
        ):
            booked.update(range(row["start_hour"], row["start_hour"] + row["hours"]))
    return jsonify(court_id=court_id, date=play_date,
                   slots=[{"hour": h, "available": h not in booked} for h in range(6, 22)])


@app.errorhandler(404)
def not_found(_):
    return error("Not found", 404)


@app.errorhandler(405)
def method_not_allowed(_):
    return error("Method not allowed", 405)


@app.errorhandler(Exception)
def crash(exc):
    if isinstance(exc, HTTPException):
        return error(exc.name, exc.code)
    app.logger.exception("Unhandled error")
    return error("Internal server error", 500)


# at import time, so the live server (gunicorn) also gets a database
if not os.path.exists(DATABASE_PATH):
    init_db()

if __name__ == "__main__":
    app.run(debug=False)
