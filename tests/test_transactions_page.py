"""The Transactions page: one month at a time from the server, with a running balance that is right on every page.
Everything that depends on SQL runs on SQLite and on embedded Postgres (the live site's database)."""
import html
import random
import re
from decimal import Decimal

import pytest

import blueprints.main as main_module
from blueprints.transactions import PAGE_SIZE
from conftest import csrf_token, own_connection, sign_in

JSON = {"Accept": "application/json"}


@pytest.fixture
def app(engine_app):
    return engine_app


@pytest.fixture
def db(app):
    yield from own_connection(app)


@pytest.fixture
def logged_in(client, db):
    return sign_in(client, db)


def fill(db, user_id: int, rows: list[tuple]) -> None:
    """rows: (date, amount, type, description[, category]), saved in this order."""
    db.executemany(
        "INSERT INTO transactions (user_id, date, category, amount, type, description, source_file, merchant_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(user_id, day, rest[0] if rest else "Groceries", float(amount), kind, text, "t.csv", text.upper()[:40]) for day, amount, kind, text, *rest in rows],
    )
    db.commit()


def figure(text: str) -> Decimal:
    return Decimal(text.replace(",", "").replace("−", "-"))


def words(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def cells(row: str) -> dict[str, str]:
    return {name: words(body) for name, body in re.findall(r'<td role="cell" class="(?:n )?(\w+)">(.*?)</td>', row, re.S)}


def entries(page: str) -> list[dict]:
    return [{"id": int(i), **cells(body)} for i, body in re.findall(r'<tr role="row" class="e" id="t(\d+)"[^>]*>(.*?)</tr>', page, re.S)]


def lines(page: str) -> dict[str, dict]:
    """The "Brought forward" and "Carried forward" lines, by their text."""
    found = [cells(body) for body in re.findall(r'<tr role="row" class="sum[^"]*">(.*?)</tr>', page, re.S)]
    return {line["dx"]: line for line in found}


def get(client, path: str) -> str:
    response = client.get(path)
    assert response.status_code == 200, (path, response.status_code)
    return response.get_data(as_text=True)


def walk(client, month: str, query: str = "") -> list[str]:
    """Every page of one month, following the page count it states."""
    first = get(client, f"/transactions?month={month}{query}")
    count = re.search(r"Page 1 of (\d+)", first)
    return [first] + [get(client, f"/transactions?month={month}{query}&page={n}") for n in range(2, int(count.group(1)) + 1 if count else 2)]


def mixed_rows() -> list[tuple]:
    """Three months with many entries a day, paise, crores, and repeats of a date and amount, saved out of date order."""
    rng = random.Random(7)
    rows = [("2026-01-15", Decimal("123456789.55"), "Income", "a house sold"), ("2026-02-10", Decimal("98765432.10"), "Expense", "a house bought")]
    for month in ("2026-01", "2026-02", "2026-04"):  # March has none
        for n in range(130):
            income = rng.random() < 0.1
            rows.append((f"{month}-{rng.randint(1, 28):02d}", Decimal(rng.randint(100, 900000)) / 100, "Income" if income else "Expense", f"entry {month} {n}"))
    rng.shuffle(rows)
    return rows


def test_signed_out_goes_to_sign_in(client):
    for path in ("/transactions", "/transactions/1"):
        assert client.get(path, follow_redirects=True).request.path == "/login"


@pytest.mark.parametrize("sort", ["old", "new"])
def test_the_running_balance_is_right_on_every_page_in_both_date_orders(client, db, logged_in, sort):
    fill(db, logged_in, mixed_rows())
    stored = db.execute("SELECT id, date, amount, type FROM transactions WHERE user_id = ? ORDER BY date, id", (logged_in,)).fetchall()
    expected, running = {}, Decimal(0)
    for row in stored:
        amount = Decimal(str(row["amount"]))
        running += amount if row["type"] == "Income" else -amount
        expected[row["id"]] = running

    seen = []
    for month in ("2026-01", "2026-02", "2026-04"):
        for page in walk(client, month, f"&sort={sort}"):
            rows = entries(page)
            assert 0 < len(rows) <= PAGE_SIZE
            assert [figure(row["bal"]) for row in rows] == [expected[row["id"]] for row in rows]
            oldest, latest = (rows[0], rows[-1]) if sort == "old" else (rows[-1], rows[0])
            moved = figure(oldest["inn"] or "0") - figure(oldest["out"] or "0")
            assert figure(lines(page)["Brought forward"]["bal"]) == expected[oldest["id"]] - moved
            assert figure(lines(page)["Carried forward"]["bal"]) == expected[latest["id"]]
            seen += [row["id"] for row in rows]
    in_order = [row["id"] for row in stored]
    by_month = [[i for i, row in zip(in_order, stored) if row["date"].startswith(m)] for m in ("2026-01", "2026-02", "2026-04")]
    assert seen == [i for ids in by_month for i in (ids if sort == "old" else ids[::-1])]  # each entry once, in order


def test_the_last_balance_is_the_overviews_balance(client, db, logged_in):
    fill(db, logged_in, mixed_rows())
    page = walk(client, "2026-04")[-1]
    overview = get(client, "/dashboard")
    have = re.search(r'<p class="fig f1[^"]*"[^>]*>(.*?)</p>', overview, re.S).group(1)
    assert figure(have.strip().replace("₹", "")) == figure(lines(page)["Carried forward"]["bal"])
    assert "own balance may differ" in page and "own balance may differ" in overview
    assert entries(overview[overview.index('id="transactions"'):])[-1]["bal"] == entries(page)[-1]["bal"]


def test_a_month_with_600_entries_is_12_pages_that_carry_forward(client, db, logged_in):
    fill(db, logged_in, [("2026-04-30", 1000, "Income", "opening")])
    fill(db, logged_in, [(f"2026-05-{n % 28 + 1:02d}", 10 + n, "Expense", f"payment {n}") for n in range(600)])
    pages = walk(client, "2026-05")
    assert len(pages) == 12 and [len(entries(page)) for page in pages] == [50] * 12
    assert figure(lines(pages[0])["Brought forward"]["bal"]) == 1000
    for earlier, later in zip(pages, pages[1:]):
        assert lines(earlier)["Carried forward"]["bal"] == lines(later)["Brought forward"]["bal"]
    assert figure(lines(pages[-1])["Carried forward"]["bal"]) == 1000 - sum(10 + n for n in range(600))


def test_5000_rows_never_load_at_once(client, db, logged_in, monkeypatch):
    fill(db, logged_in, [(f"{2024 + n % 36 // 12}-{n % 12 + 1:02d}-{n % 28 + 1:02d}", 50 + n % 977, "Income" if n % 40 == 0 else "Expense", f"shop {n % 300} {n}") for n in range(5000)])
    get(client, "/dashboard")  # works the marks out once and keeps them

    def fail(*_args, **_kwargs):
        raise AssertionError("the Transactions page read every row")

    monkeypatch.setattr(main_module, "get_user_transactions", fail)
    for query in ("", "?month=2024-06", "?month=2025-02&show=marked", "?month=2025-02&show=out&sort=large&page=2"):
        assert len(entries(get(client, f"/transactions{query}"))) <= PAGE_SIZE


def test_no_entries_says_what_to_do_next(client, logged_in):
    page = get(client, "/transactions")
    assert "No entries yet" in page and 'href="/upload"' in page and entries(page) == []


def test_one_entry_is_a_whole_page(client, db, logged_in):
    fill(db, logged_in, [("2026-03-09", "249.50", "Expense", "UPI/ZOMATO")])
    page = get(client, "/transactions")
    [row] = entries(page)
    assert (row["out"], row["inn"], row["bal"]) == ("249.50", "", "−249.50")
    assert lines(page)["Brought forward"]["bal"] == "0.00" and lines(page)["Carried forward"]["bal"] == "−249.50"
    assert "March 2026" in words(page) and "Page 1 of" not in page


FILTERED = [("&show=out", "Expense"), ("&show=in", "Income"), ("&sort=large", None), ("&sort=small", None), ("&show=out&sort=new", "Expense")]


@pytest.mark.parametrize(("query", "kind"), FILTERED)
def test_a_filter_or_amount_order_hides_the_balance_and_still_lists_each_entry_once(client, db, logged_in, query, kind):
    fill(db, logged_in, mixed_rows())
    stored = db.execute("SELECT id, amount, type FROM transactions WHERE user_id = ? AND date LIKE ?", (logged_in, "2026-02-%")).fetchall()
    pages = walk(client, "2026-02", query)
    listed = [row for page in pages for row in entries(page)]
    assert sorted(row["id"] for row in listed) == sorted(row["id"] for row in stored if kind in (None, row["type"]))
    for page in pages:
        assert "Balance ₹" not in page and all("bal" not in row for row in entries(page)) and lines(page) == {}
        assert "the balance is hidden" in words(page)
    if "sort=large" in query or "sort=small" in query:
        amounts = [figure(row["out"] or row["inn"]) for row in listed]
        assert amounts == sorted(amounts, reverse="large" in query)


def test_an_address_someone_typed_never_breaks_the_page(client, db, logged_in):
    fill(db, logged_in, [("2026-01-05", 100, "Income", "a"), ("2026-03-05", 40, "Expense", "b")])
    for query in ("month=2026-13", "month=nonsense", "month=../../etc", "month=0000-05", "month=٢٠٢٦-05", "page=0", "page=-3", "page=999", "page=x", "show=%27--", "sort=;drop", "month="):
        assert [row["bal"] for row in entries(get(client, f"/transactions?{query}"))] == ["60"], query  # the latest month
    empty = get(client, "/transactions?month=2026-02")  # between two months that have entries
    assert entries(empty) == [] and lines(empty)["Brought forward"]["bal"] == lines(empty)["Carried forward"]["bal"] == "100"
    before = get(client, "/transactions?month=2020-02")
    assert lines(before)["Carried forward"]["bal"] == "0"


def test_only_your_own_entries_months_balances_and_marks(app, db):
    asha, ravi = app.test_client(), app.test_client()
    asha_id, ravi_id = sign_in(asha, db), sign_in(ravi, db)
    steady = [(f"2026-{m:02d}-05", 649, "Expense", "ASHA SECRET FLIX", "Entertainment") for m in range(1, 7)]
    odd = [(f"2026-06-{d:02d}", 100, "Expense", f"asha snack {d}", "Dining") for d in range(1, 9)] + [("2026-06-20", 98765, "Expense", "asha phone", "Dining")]
    fill(db, asha_id, [("2025-11-01", 500000, "Income", "asha salary"), *steady, *odd])
    fill(db, ravi_id, [("2026-06-10", 700, "Income", "ravi gift"), ("2026-06-11", 200, "Expense", "ravi lunch")])

    page = get(ravi, "/transactions")
    assert [row["dx"].split(" Category")[0] for row in entries(page)] == ["ravi gift", "ravi lunch"]
    assert [row["bal"] for row in entries(page)] == ["700", "500"]  # nothing of Asha's in the balance or the opening line
    assert lines(page)["Brought forward"]["bal"] == "0"
    for path in ("/transactions", "/transactions?month=2026-05", "/transactions?month=2025-11", "/transactions?show=marked", "/dashboard"):
        shown = get(ravi, path)
        assert not re.search(r"asha|SECRET|98,765|usual</summary>", shown, re.I), path
        assert "2025-11" in path or "2025-11" not in shown, path  # no tab for a month only she has

    hers = db.execute("SELECT id FROM transactions WHERE user_id = ? ORDER BY id", (asha_id,)).fetchall()
    assert ravi.get(f"/transactions/{hers[0]['id']}").status_code == 404
    assert asha.get(f"/transactions/{hers[0]['id']}").status_code == 302
    refused = ravi.post(f"/transactions/{hers[0]['id']}/category", headers=JSON, data={
        "category": "Dining", "return_to": "transactions", "csrf_token": csrf_token(ravi, "/transactions")})
    assert refused.status_code == 404


def test_a_link_to_an_entry_lands_on_the_page_that_holds_it(client, db, logged_in):
    fill(db, logged_in, [(f"2026-05-{n % 28 + 1:02d}", 10 + n, "Expense", f"payment {n}") for n in range(130)])
    for row in db.execute("SELECT id FROM transactions WHERE user_id = ? ORDER BY date, id", (logged_in,)).fetchall()[::43]:
        response = client.get(f"/transactions/{row['id']}")
        assert response.headers["Location"].endswith(f"#t{row['id']}")
        assert row["id"] in [entry["id"] for entry in entries(get(client, response.headers["Location"].split("#")[0]))]
    for missing in ("99999999", "9" * 30):  # the second is more than a database id can hold
        assert client.get(f"/transactions/{missing}").status_code == 404


def months_of_rows(count: int) -> list[tuple]:
    return [(f"{2023 + n // 12}-{n % 12 + 1:02d}-05", 100, "Income", f"pay {n}") for n in range(count)]


def tabs(page: str) -> str:
    return re.search(r'<nav class="tabs".*?</nav>', page, re.S).group(0)


def test_36_months_are_grouped_by_year_and_12_are_not(client, db, logged_in):
    fill(db, logged_in, months_of_rows(12))
    flat = tabs(get(client, "/transactions"))
    assert 'class="year"' not in flat and len(re.findall(r"month=2023-\d\d", flat)) == 12

    fill(db, logged_in, months_of_rows(36)[12:])
    grouped = tabs(get(client, "/transactions?month=2024-03"))
    assert re.findall(r'class="year"[^>]*>(\d{4})', grouped) == ["2025", "2024", "2023"]
    # Every year is one link away; only the open year lists its months. Links with addresses, so Tab and Enter work.
    assert len(set(re.findall(r"month=2024-\d\d", grouped))) == 12
    assert set(re.findall(r"month=(2025|2023)-(\d\d)", grouped)) == {("2025", "12"), ("2023", "12")}
    assert re.search(r'month=2024-03[^"]*" aria-current="page"', grouped)
    assert all('href="' in tag and "tabindex" not in tag for tag in re.findall(r"<a [^>]*>", grouped))
    assert 'class="year"' in tabs(get(client, "/dashboard"))


def test_every_repeating_payment_is_marked_until_it_is_dismissed(client, db, logged_in):
    fill(db, logged_in, [(f"2026-{m:02d}-05", 649, "Expense", "NETFLIX", "Entertainment") for m in range(1, 7)])
    fill(db, logged_in, [(f"2026-{m:02d}-09", 90 + 37 * m * m, "Expense", f"shop {m}", "Shopping") for m in range(1, 7)])
    pages = [get(client, f"/transactions?month=2026-{m:02d}") for m in range(1, 7)]
    assert [sum("Monthly" in row["dx"] for row in entries(page)) for page in pages] == [1] * 6  # "6 payments", six marks
    assert "6 payments, last on 5 Jun 2026" in words(pages[0])
    assert [row["dx"].split(" ")[0] for row in entries(get(client, "/transactions?month=2026-02&show=marked"))] == ["NETFLIX"]

    form = re.search(r'<form method="post" action="/recurring/dismiss".*?</form>', get(client, "/transactions?month=2026-02&sort=new"), re.S).group(0)
    fields = dict(re.findall(r'name="(\w+)" value="([^"]*)"', form))
    response = client.post("/recurring/dismiss", data=fields)
    assert response.headers["Location"].endswith("/transactions?month=2026-02&sort=new#transactions")
    page = get(client, "/transactions?month=2026-02&sort=new")
    assert "Dismissed NETFLIX." in page and all("Monthly" not in row["dx"] for row in entries(page))


def test_unusual_spending_is_ringed_on_its_entry_with_the_numbers_behind_it(client, db, logged_in):
    fill(db, logged_in, [(f"2026-06-{d:02d}", 100 + d, "Expense", f"snack {d}", "Dining") for d in range(1, 9)] + [("2026-06-20", 5000, "Expense", "banquet", "Dining")])
    page = get(client, "/transactions")
    [ringed] = re.findall(r'<span class="ring">([^<]+)</span>', page)
    [marked] = [row for row in entries(page) if "× usual" in row["dx"]]
    assert ringed == "5,000" and marked["out"] == "5,000" and "You usually spend about ₹105 at a time on Dining" in marked["dx"]


def test_changing_a_category_comes_back_to_the_same_page(client, db, logged_in):
    fill(db, logged_in, [(f"2026-05-{n % 28 + 1:02d}", 10 + n, "Expense", f"payment {n}") for n in range(130)])
    page = get(client, "/transactions?month=2026-05&show=out&sort=large&page=2")
    form = re.search(r'<form method="post" action="(/transactions/\d+/category)".*?</form>', page, re.S)
    fields = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', form.group(0)))
    response = client.post(form.group(1), data={**fields, "category": "Dining"})
    assert response.headers["Location"].endswith("/transactions?month=2026-05&show=out&sort=large&page=2#transactions")
    assert "One transaction changed to Dining." in get(client, "/transactions?month=2026-05&show=out&sort=large&page=2")


def test_the_way_back_is_never_an_address_from_the_form(client, db, logged_in):
    fill(db, logged_in, [("2026-05-02", 10, "Expense", "tea")])
    row = db.execute("SELECT id FROM transactions WHERE user_id = ?", (logged_in,)).fetchone()["id"]
    bad = {"return_to": "transactions", "month": "https://evil.example", "show": "//evil", "sort": "x", "page": "evil", "back": "https://evil.example"}
    for path, extra in ((f"/transactions/{row}/category", {"category": "Dining"}),
                        ("/recurring/dismiss", {"payee": "TEA", "period_days": "30", "amount_paise": "1000"})):
        response = client.post(path, data={**bad, **extra, "csrf_token": csrf_token(client, "/transactions")})
        assert response.status_code == 302 and response.headers["Location"] == "/transactions#transactions", path


def test_paise_line_up_down_the_whole_page(client, db, logged_in):
    fill(db, logged_in, [("2026-05-02", 1200, "Income", "a"), ("2026-05-03", "99.50", "Expense", "b"), ("2026-05-04", 100, "Expense", "c")])
    rows = entries(get(client, "/transactions"))
    assert [row["bal"] for row in rows] == ["1,200.00", "1,100.50", "1,000.50"] and rows[2]["out"] == "100.00"
