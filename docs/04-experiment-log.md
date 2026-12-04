# Experiment log

## How to choose what to test

Open `/admin`, find the funnel step with the lowest "of previous", and ask five people who dropped
there why. Test a change aimed at the most common reason.

## Decide the sample size before you start

Rule of thumb for comparing two conversion rates (80% power, 5% significance):

    visitors needed per variant = 16 x p x (1 - p) / d^2

where `p` is the current rate and `d` is the smallest improvement worth detecting, both as decimals.
Example: current sign-in rate 30%, you care about a 10-point lift: 16 x 0.3 x 0.7 / 0.1^2 = 336 per variant.

On one campus you may not reach that. Then run it anyway, and report the result as a direction, not proof.
Do not stop early because the dashboard shows a low p-value on a good day.

## How to add an experiment in code

1. Add it to `EXPERIMENTS` in `backend/app/experiments.py`, e.g. `"post_form": ["control", "two_step"]`.
2. In the screen you are changing, call `useExperiment("post_form")` (see `frontend/src/pages/Landing.tsx`)
   and render the variant.
3. Deploy. `/admin` shows both variants with sign-in rate, activation rate and p-values.

Assignment is by browser, stable across visits, and split evenly.

## Log

### 1. landing_preview (pre-wired)

| Field | Entry |
| :--- | :--- |
| Hypothesis | Showing real upcoming trips before sign-in makes more visitors sign in, because they can see the app is in use |
| Control | Headline, three steps, sign-in |
| Variant | Headline, live board of upcoming trips (no names), sign-in |
| Primary metric | Visitors who sign in |
| Secondary metric | Visitors who go on to post or join a trip |
| Planned sample per variant | |
| Start and end dates | |
| Result | |
| Decision | |

One caution: the variant looks worse when the board is empty. Start this test only after the first real trips are posted.

### 2. (your next test)

| Field | Entry |
| :--- | :--- |
| Hypothesis | |
| Control | |
| Variant | |
| Primary metric | |
| Planned sample per variant | |
| Start and end dates | |
| Result | |
| Decision | |
