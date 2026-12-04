# Product brief

## Problem

A student leaving campus for the airport or a station either pays for a whole cab alone or spends time
hunting through chat groups for someone leaving at a similar time. Messages get buried, times do not line
up, and plans fall through. (Replace this paragraph with what the interviews actually showed.)

## Who it is for

Campus students travelling to or from the airports, railway stations and bus stand, mostly around
weekends, holidays and the start and end of semester.

## What success looks like

**North-star metric:** shared person-trips completed per week (a rider who confirmed the shared cab happened).

Supporting metrics, all shown on `/admin`:

| Metric | Definition |
| :--- | :--- |
| Activation | Share of signed-in users who post or join a trip |
| Match rate | Share of past person-trips that ended in a cab of two or more |
| Completion | Share of matched riders who confirm the trip happened |
| Repeat use | Share of riders who used it on two or more travel days |
| Weekly retention | Share of a sign-up week active N weeks later |

Set a target for each after the interviews and the first week of real data. Do not invent targets up front.

**A note on retention:** students travel a few times a semester, so week-on-week retention will look low
even if the product works. Repeat use on the next travel occasion is the fairer measure. Say this before
an interviewer asks.

## Funnel

Visited landing, signed in, added name and number, searched, posted or joined, matched, confirmed trip.
The step with the biggest drop is where the next experiment goes.

## In version 1

- Campus-only sign-in with Google.
- Post a trip with a time window, seats and a note.
- See cabs that fit, cabs that nearly fit, or post your own.
- Alerts when someone joins or a compatible trip appears.
- Trip page with co-riders, WhatsApp buttons, fare split, share link.
- "Did the trip happen?" confirmation afterwards.
- Admin dashboard and one A/B test.

## Deliberately not in version 1

- Booking the cab or handling payment.
- Push notifications or a WhatsApp bot.
- Ratings, reports, or same-gender-only cabs. (Revisit after interviews; the last one may be essential.)
- Routes that do not start or end at campus.

## Risks

| Risk | What to do about it |
| :--- | :--- |
| Empty board at launch (nobody to match with) | Launch just before a travel peak; get 20 real trips posted before announcing |
| Travel is seasonal | Judge by travel occasions, not calendar weeks |
| People match, then coordinate elsewhere and never return | The confirmation prompt measures this; the share link brings new people in |
| Safety and trust | Campus accounts only; numbers visible only inside a cab; ask about this in interviews |
