"""Aadukalam Sports Arena - booking API (Flask + sqlite3, no ORM)."""
import os
import re
import sqlite3
from contextlib import closing
from datetime import date
from functools import partial, wraps

from flask import Flask, g, jsonify, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.routing import IntegerConverter
from werkzeug.security import check_password_hash, generate_password_hash

import pricing

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ENV = os.environ.get("APP_ENV", "development")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret")
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")

# test accounts from the assignment brief
SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",  # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

# fail at start-up (also under gunicorn) rather than run live with a public secret
if APP_ENV == "production" and SECRET_KEY in ("", "dev-only-secret"):
    raise RuntimeError("SECRET_KEY must be set in production")

app = Flask(__name__)
app.json.sort_keys = False
MAX_ID = 2**31 - 1  # larger numbers overflow sqlite3 and would become a 500
app.url_map.converters["int"] = partial(IntegerConverter, max=MAX_ID)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_SECURE=APP_ENV == "production",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

BOOKING_SELECT = (
    "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, b.play_date, "
    "b.start_hour, b.hours, b.amount, b.status "
    "FROM bookings b JOIN courts c ON c.id = b.court_id "
)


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


@app.get("/")
def home():
    return app.send_static_file("index.html")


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


def json_body():
    """The body as a dict, or None. Requires Content-Type JSON, so other sites cannot post forms."""
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


# AI-assisted (Claude), checked by me
def current_user():
    if "user_id" not in session:
        return None
    with closing(get_db()) as con:
        row = con.execute("SELECT id, name, email, role FROM users WHERE id = ?",
                          (session["user_id"],)).fetchone()
    return dict(row) if row else None


# AI-assisted (Claude), checked by me
def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        g.user = current_user()
        if not g.user:
            return error("Login required", 401)
        return view(*args, **kwargs)
    return wrapper


def staff_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if g.user["role"] != "staff":
            return error("Staff only", 403)
        return view(*args, **kwargs)
    return wrapper


def start_session(user):
    session.clear()
    session["user_id"] = user["id"]


# AI-assisted (Claude), checked by me
@app.post("/api/auth/register")
def register():
    body = json_body()
    if body is None:
        return error("Request body must be JSON", 400)
    details = {}
    name, email, password = body.get("name"), body.get("email"), body.get("password")
    name = name.strip() if isinstance(name, str) else ""
    email = email.strip().lower() if isinstance(email, str) else ""
    if not 2 <= len(name) <= 60:
        details["name"] = "Name must be 2 to 60 characters"
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        details["email"] = "Enter a valid email address"
    if not (isinstance(password, str) and len(password) >= 8
            and re.search(r"[A-Za-z]", password) and re.search(r"[0-9]", password)):
        details["password"] = "At least 8 characters with a letter and a digit"
    if details:
        return invalid(details)
    with closing(get_db()) as con:
        try:
            with con:
                cur = con.execute(
                    "INSERT INTO users (name, email, password_hash, role) "
                    "VALUES (?, ?, ?, 'customer')",
                    (name, email, generate_password_hash(password)))
        except sqlite3.IntegrityError:
            return error("Email already registered", 409)
    user = {"id": cur.lastrowid, "name": name, "email": email, "role": "customer"}
    start_session(user)
    return jsonify(user=user), 201


# AI-assisted (Claude), checked by me
@app.post("/api/auth/login")
def login():
    body = json_body()
    if body is None:
        return error("Request body must be JSON", 400)
    email, password = body.get("email"), body.get("password")
    details = {f: "Required" for f, v in (("email", email), ("password", password))
               if not isinstance(v, str) or not v}
    if details:
        return invalid(details)
    with closing(get_db()) as con:
        row = con.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return error("Invalid email or password", 401)
    user = {k: row[k] for k in ("id", "name", "email", "role")}
    start_session(user)
    return jsonify(user=user)


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(status="logged out")


@app.get("/api/auth/me")
@login_required
def me():
    return jsonify(user=g.user)


# AI-assisted (Claude), checked by me
def slot_errors(court_id, play_date, start_hour, hours):
    """Validation shared by bookings and quotes: one entry per wrong field."""
    details = {}
    if type(court_id) is not int or not 0 < court_id <= MAX_ID:  # type(): True is an int in Python
        details["court_id"] = "Must be a number"
    if not is_date(play_date):
        details["date"] = "Must be a real date as YYYY-MM-DD"
    if type(start_hour) is not int or not 6 <= start_hour <= 21:
        details["start_hour"] = "Must be an hour from 6 to 21"
    if type(hours) is not int or not 1 <= hours <= 3:
        details["hours"] = "Must be 1, 2 or 3"
    if not details:
        message = pricing.check_slot(start_hour, hours)
        if message:
            details["slot"] = message
    return details


# AI-assisted (Claude), checked by me
@app.post("/api/bookings")
@login_required
def create_booking():
    body = json_body()
    if body is None:
        return error("Request body must be JSON", 400)
    court_id, play_date = body.get("court_id"), body.get("date")
    start_hour, hours = body.get("start_hour"), body.get("hours")
    details = slot_errors(court_id, play_date, start_hour, hours)
    if details:
        return invalid(details)
    with closing(get_db()) as con, con:
        con.execute("BEGIN IMMEDIATE")  # two people must not get the same slot
        court = find_court(con, court_id)
        if not court:
            return error("Court not found", 404)
        clash = con.execute(
            "SELECT 1 FROM bookings WHERE court_id = ? AND play_date = ? AND status = 'booked' "
            "AND start_hour < ? AND start_hour + hours > ?",
            (court_id, play_date, start_hour + hours, start_hour)).fetchone()
        if clash:
            return error("Slot already booked", 409)
        # the server decides the price; any "amount" sent by the browser is ignored
        amount = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)["total"]
        cur = con.execute(
            "INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (g.user["id"], court_id, play_date, start_hour, hours, amount))
        booking = con.execute(BOOKING_SELECT + "WHERE b.id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(booking)), 201


@app.get("/api/bookings/mine")
@login_required
def my_bookings():
    with closing(get_db()) as con:
        rows = [dict(r) for r in con.execute(
            BOOKING_SELECT + "WHERE b.user_id = ? ORDER BY b.play_date, b.start_hour",
            (g.user["id"],))]
    return jsonify(count=len(rows), bookings=rows)


# AI-assisted (Claude), checked by me
@app.post("/api/bookings/<int:booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    with closing(get_db()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        booking = con.execute(BOOKING_SELECT + "WHERE b.id = ?", (booking_id,)).fetchone()
        if not booking:
            return error("Booking not found", 404)
        if booking["user_id"] != g.user["id"] and g.user["role"] != "staff":
            return error("Not your booking", 403)
        if booking["status"] == "cancelled":
            return error("Booking already cancelled", 409)
        con.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
    return jsonify({**dict(booking), "status": "cancelled"})


# AI-assisted (Claude), checked by me
@app.get("/api/admin/bookings")
@staff_required
def admin_bookings():
    play_date = request.args.get("date")
    if not is_date(play_date):
        return invalid({"date": "Must be a real date as YYYY-MM-DD"})
    with closing(get_db()) as con:
        rows = [dict(r) for r in con.execute(
            "SELECT b.id, b.user_id, u.name AS customer_name, b.court_id, c.name AS court_name, "
            "b.play_date, b.start_hour, b.hours, b.amount, b.status FROM bookings b "
            "JOIN courts c ON c.id = b.court_id JOIN users u ON u.id = b.user_id "
            "WHERE b.play_date = ? ORDER BY b.court_id, b.start_hour", (play_date,))]
    return jsonify(count=len(rows), bookings=rows)


def as_int(text):
    """A query-string number, or None if it is not plain digits."""
    return int(text) if text and re.fullmatch(r"[0-9]{1,4}", text) else None


# AI-assisted (Claude), checked by me
@app.get("/api/quote")
def get_quote():
    court_id, start_hour, hours = (as_int(request.args.get(k))
                                   for k in ("court_id", "start_hour", "hours"))
    play_date = request.args.get("date")
    details = slot_errors(court_id, play_date, start_hour, hours)
    if details:
        return invalid(details)
    with closing(get_db()) as con:
        court = find_court(con, court_id)
    if not court:
        return error("Court not found", 404)
    price = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)
    return jsonify(court_id=court_id, date=play_date, start_hour=start_hour, hours=hours, **price)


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
