# Explaining this project in an interview

You will be asked to explain any line of it. Read these four files until you could rewrite them:
`backend/app/matching.py`, `backend/app/services.py`, `backend/app/analytics.py`, `backend/tests/test_concurrency.py`.
Then change something small yourself (a new place, a new notification) so the code is yours in practice.

## Engineering questions you should expect

**How does matching work?**
Each rider gives a time window. A cab's window is the intersection of its members' windows, so every time
inside it works for everyone. A rider can join if their window overlaps the cab's by 15 minutes or more.
Joinable cabs are ranked by shared time (50%), how full the cab becomes (30%), and how close the windows'
centres are (20%). Near misses within 90 minutes are shown with a hint on how to shift.

**Two people tap Join on the last seat at the same time. What happens?**
The join runs in one transaction that first takes a row lock on the cab (`SELECT ... FOR UPDATE`), then
re-reads the seats. The second request waits for the first to commit, sees the cab is full, and gets a
clear refusal. `test_one_free_seat_twelve_simultaneous_joins` fires twelve joins at once and checks exactly
one succeeds. Removing the lock makes that test fail with two riders in one seat.

**Could two requests deadlock?**
Yes, without care. When a solo rider joins another cab, their own solo cab is merged away, so the request
locks two cabs. If A joins B's cab while B joins A's, each could hold one lock and wait for the other.
The fix: always lock cabs in ascending id order, so there is never a circular wait. There is a test for it.

**What stops someone being in the same cab twice?**
A partial unique index on (cab, rider) where the rider has not left. The database enforces it even if
application code has a bug.

**Why store each member's own window?**
So that when someone leaves, the cab's window can be recomputed from whoever remains.

**Why Postgres, and why no queue or cache?**
The hard part is correctness under concurrent bookings, which a relational database with transactions
solves directly. At campus scale a queue or cache would add moving parts without solving a real problem.

**What would you change at 100 times the users?**
Matching already uses an index on (place, direction, status, start time). Next: send notifications from a
background worker, add rate limiting, paginate the board, and move analytics to a read replica.

**How is sign-in secured?**
Google signs a token proving the email. The server verifies the signature and audience, checks the campus
domain, then sets its own HTTP-only session cookie. Phone numbers are returned only to members of the same cab.

**How is it tested?**
23 tests against a real Postgres: pure matching logic, full API flows, three concurrency races, and the
dashboard numbers checked against a scenario worked out by hand.

## Product questions you should expect

- **How did you know this was worth building?** The interviews. Have the one-page summary ready.
- **What is your north-star metric and why?** Completed shared person-trips per week. It counts the outcome
  the user wanted, not a click.
- **Where was the biggest funnel drop and what did you do?** Answer from `/admin` and your experiment log.
- **Why is weekly retention low?** Travel is occasional. Repeat use on the next travel day is the fair measure.
- **What did you choose not to build?** Payments, booking, ratings. Explain why each could wait.
- **What went wrong?** Have a true answer. An inconclusive experiment or a quiet launch week is a good one.

## Resume lines, to fill in only with real numbers from /admin

- Built and launched Saath, a campus cab-pooling web app (React, TypeScript, FastAPI, Postgres), to ___ students in ___ weeks.
- Matched ___% of ___ posted person-trips into shared cabs; ___ riders confirmed completed shared trips.
- Made seat booking safe under simultaneous requests using row-level locks with ordered locking; 23 tests including concurrency races.
- Interviewed ___ students before building; raised ___ from ___% to ___% by ___ (A/B test, n = ___ per variant).

Leave out any line whose blanks you cannot fill truthfully.
