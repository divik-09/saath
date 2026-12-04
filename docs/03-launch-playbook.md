# Launch playbook (about six weeks)

Timing matters more than anything else here. A pooling app is useless when nobody is travelling, and at
its best in the days before everyone leaves. Check the academic calendar and aim the launch at the next
big exit: end of semester, a long weekend, or a festival break.

## Week 1: interviews

- Run the 10-15 conversations in `01-interview-guide.md`.
- Write the one-page summary. Adjust the product and the fare table.

## Week 2: get it live

- Fix fares and places in `backend/app/places.py`.
- Set up Google sign-in, deploy, and test the whole flow on two phones with a friend.
- Put your email in `ADMIN_EMAILS` and check `/admin` loads.

## Week 3: fill the board, then announce

- **Before announcing,** ask 15-20 people you know who are really travelling to post their real trips.
  An empty board on day one is the most common way these launches fail.
- Then announce where students already look for co-riders: hostel and batch WhatsApp groups, the mess
  notice board, student council channels. One line and the link.
- Use the "Share this trip" button yourself. Every posted trip is an advert for the next rider.
- Leave the `landing_preview` experiment running from the first announcement.

## Weeks 4-5: watch, fix, test

- Look at `/admin` daily. Note the funnel step with the largest drop.
- Message five people who dropped at that step and ask why. Fix the most common reason.
- If traffic allows, run one experiment on that step and record it in `04-experiment-log.md`.
- After each travel day, nudge riders to answer "Did you share this cab?" so completion is measured.

## Week 6: write it up

A two-page case study, public on GitHub or a blog:

1. The problem and what the interviews showed.
2. What you built and one hard engineering decision (see `05-interview-notes.md`).
3. The numbers from `/admin`, with the date range and what each one means.
4. What you changed after launch and what happened.
5. What you would do next.

## Keeping the numbers honest

- Quote only what `/admin` shows for real users, with the date range.
- Never run the demo seed against the live database.
- "Estimated savings" depends on your fare table. Call it an estimate.
- If an experiment did not reach its planned sample, report it as inconclusive. That is a fine result.
