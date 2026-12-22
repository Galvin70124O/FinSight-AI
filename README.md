# FinSight AI

FinSight AI turns your bank statement into a passbook you can read. You import
the statement as your bank's website gives it (CSV or Excel), or a CSV of your
own; when rows have no category, FinSight suggests one and you check it before
saving. Each month is a page of entries with money out, money in and a running
balance, and marks on the payments that repeat or look unusual. The overview adds
spending by category, a forecast for next month with its range, and a health
score with its working. Amounts are in rupees with Indian digit grouping
(₹1,25,000).

Built with Flask, pandas and scikit-learn. Data is stored in SQLite locally or
Postgres in production. The charts are plain HTML and the app serves its own
font, so pages make no requests to other sites.

## Screenshots

Real captures of the app with the bundled sample data, in both themes.

| Page | Desktop, light | Desktop, dark | Phone, light | Phone, dark |
| --- | --- | --- | --- | --- |
| Landing | [![Landing page, light](docs/screenshots/landing-1440-light.png)](docs/screenshots/landing-1440-light.png) | [![Landing page, dark](docs/screenshots/landing-1440-dark.png)](docs/screenshots/landing-1440-dark.png) | [![Landing page on a phone, light](docs/screenshots/landing-390-light.png)](docs/screenshots/landing-390-light.png) | [![Landing page on a phone, dark](docs/screenshots/landing-390-dark.png)](docs/screenshots/landing-390-dark.png) |
| Overview | [![Overview with sample data, light](docs/screenshots/dashboard-1440-light.png)](docs/screenshots/dashboard-1440-light.png) | [![Overview with sample data, dark](docs/screenshots/dashboard-1440-dark.png)](docs/screenshots/dashboard-1440-dark.png) | [![Overview on a phone, light](docs/screenshots/dashboard-390-light.png)](docs/screenshots/dashboard-390-light.png) | [![Overview on a phone, dark](docs/screenshots/dashboard-390-dark.png)](docs/screenshots/dashboard-390-dark.png) |
| Transactions | [![A month of entries with two kinds of mark, light](docs/screenshots/transactions-1440-light.png)](docs/screenshots/transactions-1440-light.png) | [![A month of entries with two kinds of mark, dark](docs/screenshots/transactions-1440-dark.png)](docs/screenshots/transactions-1440-dark.png) | [![A month of entries on a phone, light](docs/screenshots/transactions-390-light.png)](docs/screenshots/transactions-390-light.png) | [![A month of entries on a phone, dark](docs/screenshots/transactions-390-dark.png)](docs/screenshots/transactions-390-dark.png) |
| Savings goal | [![Goal form, light](docs/screenshots/goal-1440-light.png)](docs/screenshots/goal-1440-light.png) | [![Goal form, dark](docs/screenshots/goal-1440-dark.png)](docs/screenshots/goal-1440-dark.png) | [![Goal form on a phone, light](docs/screenshots/goal-390-light.png)](docs/screenshots/goal-390-light.png) | [![Goal form on a phone, dark](docs/screenshots/goal-390-dark.png)](docs/screenshots/goal-390-dark.png) |
| Import | [![Import page, light](docs/screenshots/upload-1440-light.png)](docs/screenshots/upload-1440-light.png) | [![Import page, dark](docs/screenshots/upload-1440-dark.png)](docs/screenshots/upload-1440-dark.png) | [![Import page on a phone, light](docs/screenshots/upload-390-light.png)](docs/screenshots/upload-390-light.png) | [![Import page on a phone, dark](docs/screenshots/upload-390-dark.png)](docs/screenshots/upload-390-dark.png) |
| Column screen | [![Column screen for an unknown bank layout, light](docs/screenshots/import-columns-1440-light.png)](docs/screenshots/import-columns-1440-light.png) | [![Column screen for an unknown bank layout, dark](docs/screenshots/import-columns-1440-dark.png)](docs/screenshots/import-columns-1440-dark.png) | [![Column screen for an unknown bank layout on a phone, light](docs/screenshots/import-columns-390-light.png)](docs/screenshots/import-columns-390-light.png) | [![Column screen for an unknown bank layout on a phone, dark](docs/screenshots/import-columns-390-dark.png)](docs/screenshots/import-columns-390-dark.png) |
| Category review | [![Category review step, light](docs/screenshots/import-review-1440-light.png)](docs/screenshots/import-review-1440-light.png) | [![Category review step, dark](docs/screenshots/import-review-1440-dark.png)](docs/screenshots/import-review-1440-dark.png) | [![Category review on a phone, light](docs/screenshots/import-review-390-light.png)](docs/screenshots/import-review-390-light.png) | [![Category review on a phone, dark](docs/screenshots/import-review-390-dark.png)](docs/screenshots/import-review-390-dark.png) |
| Categories | [![Categories page, light](docs/screenshots/categories-1440-light.png)](docs/screenshots/categories-1440-light.png) | [![Categories page, dark](docs/screenshots/categories-1440-dark.png)](docs/screenshots/categories-1440-dark.png) | [![Categories page on a phone, light](docs/screenshots/categories-390-light.png)](docs/screenshots/categories-390-light.png) | [![Categories page on a phone, dark](docs/screenshots/categories-390-dark.png)](docs/screenshots/categories-390-dark.png) |
| Error page | [![Friendly error page, light](docs/screenshots/error-500-1440-light.png)](docs/screenshots/error-500-1440-light.png) | [![Friendly error page, dark](docs/screenshots/error-500-1440-dark.png)](docs/screenshots/error-500-1440-dark.png) | [![Friendly error page on a phone, light](docs/screenshots/error-500-390-light.png)](docs/screenshots/error-500-390-light.png) | [![Friendly error page on a phone, dark](docs/screenshots/error-500-390-dark.png)](docs/screenshots/error-500-390-dark.png) |

Sign-in, sign-up, privacy, terms, the 404 page, the first-run overview and the
phone's month summary are in [docs/screenshots](docs/screenshots). To take them all
again, see [Regenerating the screenshots](#regenerating-the-screenshots).

## Features

- Accounts with hashed passwords (12 characters minimum for new accounts),
  CSRF-protected forms and POST-only logout.
- **Sign-in limits** kept in the database, so every server process counts the
  same tries: 5 failed sign-ins per username and 30 per address in 15 minutes,
  and 5 sign-ups per username in 15 minutes and 10 per address in an hour (a
  hostel or campus network shares one address).
- **Security headers** on every response: a Content-Security-Policy that allows
  only the app's own scripts, styles, fonts and images, plus `X-Frame-Options:
  DENY`, `nosniff` and a same-origin referrer policy. An unexpected error shows
  a plain error page with no details.
- **Delete your account** on the import page: removes the account, every
  transaction, the cached insights, your category corrections, your saved
  column choices, your savings goals and the recurring payments you dismissed
  at once, after a password check.
- **Bank statements as downloaded**: CSV, .xlsx or .xls, read in memory and
  never stored on disk (2 MB limit, with advice to split bigger files). When
  FinSight can't tell which column is which, it asks once and remembers (see
  [Importing bank statements](#importing-bank-statements)). Re-importing the
  same rows does not create duplicates.
- **Categories filled in** when a file has none: keyword rules, then a small
  model, and your own corrections always win. You check every suggestion,
  grouped by merchant, before anything is saved (see
  [How categories are chosen](#how-categories-are-chosen)).
- **Categories page** to fix categories later: every merchant with its
  current category, Uncategorized first and searchable. Change all of a
  merchant's transactions at once, or open it and change single
  transactions. Picking a category saves it straight away, and a toast
  offers Undo, which puts back every row's earlier category. Any entry on the
  transactions page or the overview can be changed the same way.
- **Load sample data** on an empty overview: eight months of sample
  transactions loaded into your account only.
- **An overview that answers first**: what you have, what you saved this month
  compared with last month, and the biggest payment that needs a look. The balance
  counts from your first imported entry, so your bank's own may differ.
- **Transactions by month**: tabs on the page edge turn the months, and group by
  year once there are more than 12. The database reads one month at a time, 50
  entries to a page. Show money in, money out or marked entries only, and order by
  date or amount. The running balance is hidden when a filter or an order by amount
  would make it misleading.
- **Marks on the entries**: a red ring on an unusual amount ("18× usual") and a
  loop on a payment that repeats ("Monthly"). Open a mark to see why it is there,
  or to dismiss it.
- Charts: income and spending per month, spending by category (the top seven
  and "Everything else", so shares add up to 100%), and spending over time with
  next month's 80% forecast range as a dashed bar. Each one has "Show the
  numbers". Months are grouped by year and month ("Jan 2025"), so different years
  never merge.
- Financial health score with a breakdown of what each part added and cost.
- **Recurring payments**: the same payee at about the same amount and a steady
  gap (weekly to yearly), three times or more, with when it was last paid, when
  it's next expected and what it costs a year. Dismiss one that isn't really
  recurring; it folds away under "N dismissed · Show", where Restore brings it
  back.
- **Savings goals**: a name, a target and a date. Each goal shows what it needs
  a month and when your own average savings could reach it, assuming all your
  savings go to that goal. Deleting a goal offers Undo for 10 minutes, once.
- Plain-language [Privacy](templates/privacy.html) and
  [Terms](templates/terms.html) pages, linked from every footer.

## Run it locally

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

# Windows PowerShell: $env:FLASK_DEBUG="1"; python app.py
FLASK_DEBUG=1 python app.py
```

Open http://127.0.0.1:5000, create an account, then import a statement or
click **Load sample data**.

The dev requirements add pytest, Playwright (for the screenshots), `xlwt` (to
write the old-Excel test statement) and `pgserver`, an embedded Postgres that
`tests/test_double_import.py` uses to check that a double-tapped import saves
once on Postgres as well as SQLite. Those Postgres cases are skipped where
`pgserver` isn't installed.

Run the tests with:

```bash
python -m pytest
```

GitHub runs the same tests on every pull request
(`.github/workflows/tests.yml`), with no secrets and only throwaway databases.

### Regenerating the screenshots

```bash
python scripts/screenshots.py
```

This starts the app on a throwaway database, signs up made-up users, loads the
sample data and two made-up statements, and saves every page to
`docs/screenshots/` at 1440 and 390 px, light and dark. It needs the dev
requirements (Playwright) and Google Chrome, or Playwright's own Chromium
(`playwright install chromium`); only the pictures are kept.

### Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | random per run (local only) | Signs sessions. **Required in production**; the app refuses to start without it. |
| `ENVIRONMENT` | unset | Set to `production` to enable production checks. Render's `RENDER` variable does the same. |
| `DATABASE_PATH` | `instance/finsight_ai.db` | SQLite file used when `DATABASE_URL` is not set. |
| `DATABASE_URL` | unset | A `postgres://` / `postgresql://` URL switches storage to Postgres. |
| `FLASK_DEBUG` | unset | `1` turns on the debugger and auto-reload (local only). |
| `LOG_LEVEL` | `INFO` | `DEBUG` also logs the address each sign-in attempt is counted under. Use it to check a deploy, then remove it. |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Where `python app.py` listens. It binds to `0.0.0.0` only in production without debug. |

## Importing bank statements

Upload the statement as net banking gives it: CSV, Excel (.xlsx) or old Excel
(.xls), up to 2 MB. Only the first sheet is read. PDF statements and workbooks
with macros are refused with a message saying what to do instead.

- **Finding the transactions.** FinSight looks for the row of column names
  (Date, Narration, Debit, Credit and so on) in the first 40 rows, passing over
  the account details above it, and reads down to a summary row such as
  "Closing balance" or three blank rows. Debit and Credit columns, or one
  Amount column with Dr/Cr, Indian amounts such as `1,25,000.00` and day-first
  dates are all read.
- **Known layouts.** Column names and date formats for HDFC Bank, State Bank of
  India, ICICI Bank, Axis Bank and Kotak Mahindra Bank are in
  `ml/bank_presets.json`. They are approximations taken from open-source
  statement parsers (each bank lists its sources there), not from the banks,
  so check them against a real statement.
- **The column screen.** For any other layout, or when a date such as
  `03/04/2026` could be day-first or month-first, FinSight shows each column
  with its first values and asks what it holds. The answer is saved for your
  account, as a one-way fingerprint of the header row and the role of each
  column (nothing from the rows), and the next statement with the same columns
  imports without asking.
- **Rows that need fixing stop the import.** A row with money but an unreadable
  date, an amount that isn't a number, or both a debit and a credit is named by
  its row number as Excel shows it, and nothing is saved, so a balance never
  goes wrong unnoticed. Rows with neither a debit nor a credit (an opening
  balance, the second line of a long narration) are skipped and counted.
- Between steps, the file's rows wait in the page itself, signed so they can't
  be altered, and expire after an hour. Nothing is written to disk.

## CSV format

A CSV of your own needs one row per transaction, with a header row. Column
names are case-insensitive.

| Column | Required | Example | Notes |
| --- | --- | --- | --- |
| `Date` | yes | `2025-01-31` | `YYYY-MM-DD` is safest. A file with other dates (`31/01/2025`, `Oct 5, 2025`) goes through the statement reader: day first unless the file shows otherwise, and the column screen asks when a date could be read either way. |
| `Category` | no | `Groceries` | Free text. Leave the column out, or a cell blank, and a category is suggested for you to check. Anomalies are judged within each category. |
| `Amount` | yes | `2450.50` | Positive number in rupees, no currency symbol or commas. |
| `Type` | yes | `Expense` | `Income` or `Expense`; `Dr` and `Cr` are read too, through the statement reader. In a file read the original way (ISO dates, Income/Expense), other values are skipped; in one read by the statement reader, they stop the import with the row number. |
| `Description` | yes | `Weekly groceries` | Free text. |

```csv
Date,Category,Amount,Type,Description
2025-01-01,Income,85000,Income,Monthly salary
2025-01-03,Rent,22000,Expense,Flat rent
2025-01-04,Groceries,2450.50,Expense,Weekly groceries
```

Rows with an unreadable date, a missing or non-positive amount, or an unknown
type are dropped. Duplicates (same date, amount, type and description, ignoring
case and spacing in the description) are imported once; the category is left
out of that check because it can be suggested or corrected.
`dataset/sample_transactions.csv` is a full example.

## How categories are chosen

Bank statements rarely have a category column. They have descriptions such as
`UPI/ZOMATO LTD/412345678901/Paid via PhonePe` or `NEFT-HDFCN52026...-HOSTEL FEE`.
When rows have no category, FinSight suggests one per merchant and shows every
suggestion on a review page before anything is saved. Three layers decide, in
this order (`ml/categorise.py`):

1. **Your corrections.** When you change a merchant's category with
   "Remember" ticked (on the review page, or with "Change all to" on the
   Categories page), the merchant name and your category are saved for your
   account and always win on later imports. They never affect another
   account. "Remember" is ticked by default for businesses and unticked for
   transfers to people: a P2A transfer, a personal UPI handle, or a name such
   as `RAHUL S` in a UPI, IMPS or NEFT description (a plain note such as
   "Dinner out" counts as a business). Next month's transfer to the same
   person may be for something else. Changing a single transaction is never
   remembered.
2. **Keyword rules.** The description is cleaned first: upper case; UPI, NEFT,
   IMPS, ACH and similar prefixes, reference and card numbers, dates, branch
   codes and the `@okaxis` part of UPI handles are removed. Then a fixed list of
   keywords in `ml/merchant_rules.json` is checked top to bottom, so the more
   specific rule wins: ZOMATO is Dining but a Zomato REFUND is Income,
   INSTAMART is Groceries, BESCOM is Utilities.
3. **A small model** for names no rule knows: TF-IDF on 3–5 character pieces
   of the cleaned description, then logistic regression (scikit-learn). If it is
   less than 60% sure, the merchant is marked "Needs a category" for you to
   choose. Merchants you leave unset are saved as `Uncategorized`.

The model is trained once, offline, by `scripts/train_categoriser.py` on
`dataset/seed_descriptions.csv`: 396 made-up Indian bank descriptions in UPI,
NEFT, IMPS, ACH, POS, card, bill-pay and ATM formats, 36 per category. Every
reference, person, employer and local shop in it is invented; brand names
appear only where the rules need them, and about 40% of the rows match no rule
on purpose. The trained file, `ml/categoriser.joblib` (about 170 KB), ships
with the code and is loaded when the app starts. The app never trains, and
your transactions are never used to train anything.

On a held-out fifth of the seed merchants (names the model never saw), rules
alone categorise 73.3% of rows correctly and rules plus the model 82.7%
("Needs a category" counts as wrong in both). That is measured on fictional
data, so read it as a sanity check, not a promise about your bank's
statements. Payments to people (`UPI/RAHUL S/...`) are usually left as "Needs a
category", which is the honest answer.

Categories offered: Dining, Groceries, Transport, Utilities, Rent, Shopping,
Entertainment, Healthcare, Education, Cash, Income and Other, then up to 20
categories you already use.

**The review page.** One row per merchant: "Needs a category" first, then the
model's least sure guesses, then rules and corrections; changing a merchant
changes all its rows. Until you press Save, the parsed rows wait in the page
itself, signed with `SECRET_KEY` so they cannot be altered, and expire after an
hour. Nothing is written to the database or to disk before Save. Save checks
every chosen category on the server and is safe to press twice: each review
carries a one-time token, so a double tap or a resubmitted form imports once.
A 2 MB file (about 31,000 rows) makes a Save request of about 880 KB, well
inside the 2 MB request limit.

To change the rules or the seed data, edit them and run
`python scripts/train_categoriser.py`; it prints both accuracies and saves the
model. Run it again after changing the scikit-learn version too: the app only
loads a model saved by the version it runs (pinned in `requirements.txt`) and
otherwise falls back to your corrections and the rules.

## How the "AI" works

There is no deep learning here. The app uses small statistical models that you
can check by hand. They are computed once per user when data is imported and
cached in the database (`user_insights` table). Nothing is shared between
users. (The one saved model, for categories, is described
[above](#how-categories-are-chosen): it is trained on made-up descriptions and
ships with the code.)

**Spending forecast.** Expenses are totalled per calendar month; months with
no spending count as ₹0. A straight-line trend (scikit-learn
`LinearRegression`) is fitted to those totals and extended one month ahead.
The range is a standard 80% regression prediction interval: it comes from how
far past months sat from the trend line, so it is wide when spending is
erratic or history is short.

- Fewer than 3 months: no forecast, just "need at least 3 months of data".
- 3–5 months: forecast shown and labelled *low confidence*.
- 6 or more months: shown normally.

A straight line cannot know about festivals, one-off purchases or a pay rise,
and a single large purchase pulls the trend up. Treat the forecast as a rough
guide.

**Unusual transactions.** Each expense is compared with the median of its own
category, scaled by the median absolute deviation (MAD). This is the
"modified z-score"; an expense is flagged when it scores above 3.5, i.e. it is
much higher than usual. Lower-than-usual amounts are never flagged. If every
amount in a category is identical (rent, a fixed subscription), MAD is 0, and
an amount is flagged only if it is more than 50% above the usual one. Categories with fewer than 4 expenses are skipped
because there is no "usual" yet. Income is never flagged.

**Health score (0–100).** Calculated in one place, `ml/health_score.py`, and
shown with its breakdown on the dashboard:

| Part | Points | Full marks when |
| --- | --- | --- |
| Savings rate | 50 | you keep 20% or more of your income |
| Months covered | 25 | income covered spending in every month |
| Steady spending | 25 | monthly spending barely varies (needs 2+ months) |

If a part cannot be measured yet, the score is scaled to the parts that can.
With no income recorded there is no score; the dashboard asks you to add
income transactions instead. 80+ is "Healthy", 60–79 "Stable", below that
"Needs attention". The weights are a judgement call, not a financial standard.

**Tip.** The dashboard points at your largest *variable* expense category
(categories where every payment is identical, like rent, are skipped). It
shows what that category costs per month on average, and what a 10% cut
would save.

## Deploying on Render

1. Create a Web Service from this repo.
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
2. Set `SECRET_KEY` to a long random value. Without it the service will not
   start.
3. **Use Postgres for data you want to keep.** Render's free web services have
   an ephemeral disk that is wiped on every deploy and restart, so a SQLite file
   there loses all accounts and transactions. Create a Postgres database (on
   Render or elsewhere) and set `DATABASE_URL` to its connection string. Tables
   are created automatically on start.
4. Nothing trains during the build or at start: the category model
   (`ml/categoriser.joblib`) is committed and only loaded. `scikit-learn` is
   pinned to the version that saved it.
5. **Check which address the sign-in limit counts.** The app reads Cloudflare's
   `CF-Connecting-IP` header, which Render's edge should set and overwrite. After
   the first deploy, set `LOG_LEVEL=DEBUG`, sign in once, and find
   `Sign-in attempt from <address>` in the service's Logs. It should match your
   public address (any "what is my IP" page), not a `10.x` address of Render's.
   Then sign in again with a made-up `CF-Connecting-IP: 203.0.113.9` header
   (a browser extension that edits request headers can add it): the log should
   still show your real address. Remove `LOG_LEVEL` afterwards. If the made-up
   address does show up, a visitor can dodge the per-address count, but the
   limit of 5 failed sign-ins per username still holds.

## Project structure

```
app.py               Application factory, CSRF, error handlers (404, 413)
config.py            Settings from environment variables
database.py          SQLite / Postgres connection and schema
models.py            Users, transactions, cached insights, category corrections, goals, dismissals, account deletion
utils.py             CSV cleaning, dashboard numbers, chart specs, ₹ formatting
blueprints/          Routes (auth, overview, transactions, import, sample data, goals, recurring, privacy, terms)
ml/                  Forecast, anomaly detection, health score, categories (rules + model), recurring payments, goals
templates/           Pages (Jinja); _ledger.html draws the entries, _charts.html the charts
static/style.css     The design system: tokens first, then components
static/app.js        Chart read-outs, category saving, Undo, command menu
static/theme.js      Light or dark, applied before the first paint
static/fonts/        Anek Latin (OFL 1.1), self-hosted
scripts/             screenshots.py, train_categoriser.py
DESIGN.md            How the design works: colours, type, layout, components
docs/DECISIONS.md    Choices already made, and why
docs/screenshots/    Every page, in both themes and two sizes
.github/workflows/   Tests on pull requests
dataset/             Sample data, and the made-up seed descriptions the category model learns from
tests/               pytest suite
```

## Design system

FinSight looks like a bank passbook: facing pages with a stitched fold, month tabs
on the edge, and near-black ink on neutral white with one copper accent. Light is
the default, and the button in the top bar switches to dark.

[DESIGN.md](DESIGN.md) has the colours, type, layout and components, and
[docs/DECISIONS.md](docs/DECISIONS.md) has the reasons behind them. All values are at
the top of `static/style.css`; change them there and nowhere else.
