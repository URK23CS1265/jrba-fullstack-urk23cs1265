# Aadukalam Sports Arena – court booking

Customers register, log in, see free hours for a court, get a price quote, book and cancel.
Staff can list every booking for a day. Flask + `sqlite3` (no ORM) and plain HTML, CSS and JavaScript.

**Live link:** not deployed yet (see "Put it online").

## How to run

```
python -m venv .venv
.venv\Scripts\activate          (Windows)   or   source .venv/bin/activate   (Mac/Linux)
pip install -r requirements.txt
python app.py                   # http://127.0.0.1:5000  (creates arena.db on first start)
python -m pytest
node --test tests/quote.test.js
```

Test accounts: `arun@example.com` / `Arun@2026` (customer), `nandhini@aadukalam.in` / `Staff@2026` (staff).

## Environment variables

| Name | Default | What it is |
|------|---------|------------|
| `APP_ENV` | `development` | `production` on the live host (turns on the Secure cookie) |
| `SECRET_KEY` | `dev-only-secret` | Signs the session cookie; must be set in production |
| `DATABASE_PATH` | `arena.db` | SQLite database file |

## Put it online

On Render: New → Web Service → this repository. Build `pip install -r requirements.txt`,
start `gunicorn app:app`, instance type Free. Add `APP_ENV=production` and a long random `SECRET_KEY`.
The free disk is not permanent: after a restart the database is rebuilt from the seed data.

## API endpoints

| Method | Path | Who | Success |
|--------|------|-----|---------|
| GET | `/api/health` | anyone | 200 |
| GET | `/api/courts?sport=` | anyone | 200 |
| GET | `/api/courts/<id>` | anyone | 200 |
| GET | `/api/courts/<id>/slots?date=` | anyone | 200 |
| GET | `/api/quote?court_id=&date=&start_hour=&hours=` | anyone | 200 |
| POST | `/api/auth/register` | anyone | 201 |
| POST | `/api/auth/login` | anyone | 200 |
| POST | `/api/auth/logout` | anyone | 200 |
| GET | `/api/auth/me` | logged in | 200 |
| POST | `/api/bookings` | logged in | 201 |
| GET | `/api/bookings/mine` | logged in | 200 |
| POST | `/api/bookings/<id>/cancel` | owner or staff | 200 |
| GET | `/api/admin/bookings?date=` | staff | 200 |
