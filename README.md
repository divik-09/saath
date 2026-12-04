# Saath: cab pooling for campus

Students post when they are leaving campus for the airport or station (or coming back), get matched with
others going the same way in an overlapping time window, coordinate on WhatsApp, and split the fare.

Built for BITS Goa, but the campus, places and email domain are all configuration.

## What is in here

| Part | What it does |
| :--- | :--- |
| `frontend/` | React + TypeScript app, phone-first. Landing, sign-in, post or find a trip, trip page, alerts, admin dashboard. |
| `backend/` | FastAPI + SQLAlchemy + Postgres. Matching, seat booking with row locks, notifications, analytics SQL, A/B testing. |
| `backend/tests/` | 23 tests against a real Postgres: matching logic, full API flows, simultaneous-join races, dashboard numbers. |
| `docs/` | Interview guide, PRD, launch playbook, experiment log, and notes for explaining the build in an interview. |
| `Dockerfile` | One image that serves both the app and the API. |

## How matching works, in one paragraph

Every rider gives a window they can leave in ("between 2 and 4 pm"). A cab's window is the overlap of
everyone's windows, so any time inside it suits the whole group. You can join a cab if your window overlaps
its window by at least 15 minutes and it has seats. Cabs that just miss are shown as "close, if you shift
your time". If nothing fits, your trip is posted as a cab of one and you are alerted when someone compatible
appears. The code is in `backend/app/matching.py` (pure logic) and `backend/app/services.py` (database).

## Run it locally

You need Docker, Python 3.12 and Node 20 or newer.

```bash
make db                                   # Postgres in Docker, plus the test database
cp .env.example backend/.env
cd backend && pip install -r requirements-dev.txt && cd ..
make api                                  # terminal 1: API on http://localhost:8000
make web                                  # terminal 2: app on http://localhost:5173
make seed                                 # optional: made-up riders so the board is not empty
```

Open http://localhost:5173 and use the "Development sign-in" box with any campus-domain email.
Put your own email in `ADMIN_EMAILS` to see the dashboard at `/admin`.

Run the tests with `make test`.

## Set up Google sign-in

1. In Google Cloud Console, create a project, then go to APIs & Services, Credentials.
2. Create an OAuth client ID of type "Web application".
3. Under "Authorized JavaScript origins" add `http://localhost:5173` and your live URL.
4. Copy the client ID into `GOOGLE_CLIENT_ID`.

The server verifies Google's signed token, then accepts only emails whose domain is in
`ALLOWED_EMAIL_DOMAINS`. Confirm that value matches the domain of your campus Google account.

## Deploy

1. Create a Postgres database (Supabase, Neon, or your host's own) and copy its connection URL.
2. Deploy the Dockerfile to any host that runs containers. `render.yaml` is included as one option.
3. Set `ENV=prod`, `SECRET_KEY`, `DATABASE_URL`, `PUBLIC_URL`, `GOOGLE_CLIENT_ID`, `ALLOWED_EMAIL_DOMAINS`, `ADMIN_EMAILS`.
4. The container applies database migrations on start. Check `https://your-url/healthz` returns `{"ok": true}`.

With `ENV=prod` the development sign-in is off, cookies are HTTPS-only, and the server refuses to start
with the default `SECRET_KEY`.

## Before you launch

- **Fares:** `backend/app/places.py` holds placeholder cab fares. Replace them with what students really pay.
- **Places:** add or remove destinations in the same file.
- **Email domain:** confirm `ALLOWED_EMAIL_DOMAINS`.
- **Never seed production:** `make seed` is for local use; demo rows would corrupt the dashboard numbers.

## Known limits (honest list)

- Alerts are in-app, plus email if you configure SMTP. There is no push notification or WhatsApp bot.
- Riders coordinate and pay each other themselves. The app does not book cabs or move money.
- No rate limiting or abuse reporting yet. Access is limited to campus accounts, which is the main safeguard.
- The Docker image and the live Google sign-in flow could not be exercised in the environment this was
  built in. The sign-in logic is tested with a stand-in for Google's verifier. Test both on first deploy.

## Layout

```
backend/app/matching.py     time-window matching and ranking (no database)
backend/app/services.py     post, join, leave, confirm; row locking lives here
backend/app/analytics.py    funnel, match rate, retention, experiment results (SQL)
backend/app/experiments.py  A/B assignment
backend/app/main.py         HTTP routes
backend/alembic/            database migrations
frontend/src/pages/         one file per screen
```
