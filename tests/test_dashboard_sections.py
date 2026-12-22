"""The dashboard's Savings goals and Recurring payments sections: filled, empty, Undo once, Restore after a price change."""
import html
import re
from datetime import date

import pandas as pd

from conftest import csrf_token
from models import dismiss_recurring, get_dismissed, save_transactions

NEXT_YEAR = f"{date.today().year + 1}-06-01"


def months_of(netflix: float | None = 649.0) -> pd.DataFrame:
    rows = []
    groceries = [1200.0, 4800.0, 2500.0, 7000.0, 3900.0, 900.0]  # too uneven to be a recurring payment
    for month, grocery in zip(range(5, 11), groceries):
        rows.append({"Date": f"2026-{month:02d}-01", "Category": "Salary", "Amount": 50000.0 + month * 1000, "Type": "Income", "Description": "SALARY ACME"})
        rows.append({"Date": f"2026-{month:02d}-12", "Category": "Groceries", "Amount": grocery, "Type": "Expense", "Description": "BIGBASKET"})
        if netflix:
            rows.append({"Date": f"2026-{month:02d}-05", "Category": "Entertainment", "Amount": netflix, "Type": "Expense", "Description": "NETFLIX.COM"})
    return pd.DataFrame(rows)


def form_fields(page: str, action: str) -> dict:
    form = re.search(rf'<form method="post" action="{re.escape(action)}".*?</form>', page, re.S)
    assert form, f"no form posting to {action}"
    return {name: html.unescape(value) for name, value in re.findall(r'name="(\w+)" value="([^"]*)"', form.group(0))}


def dashboard(client) -> str:
    return client.get("/dashboard").get_data(as_text=True)


def unusual(count: int) -> pd.DataFrame:
    """A steady ₹100 snack habit, then `count` far bigger payments, the biggest neither first nor last."""
    rows = [{"Date": "2026-05-01", "Category": "Salary", "Amount": 90000.0, "Type": "Income", "Description": "SALARY ACME"}]
    rows += [{"Date": f"2026-06-{day:02d}", "Category": "Dining", "Amount": 100.0, "Type": "Expense", "Description": f"SNACK {day}"} for day in range(1, 12)]
    big = [("2026-06-12", 5000.0, "PARTY"), ("2026-06-13", 9000.0, "WEDDING DINNER"), ("2026-06-14", 7000.0, "BUFFET")][:count]
    return pd.DataFrame(rows + [{"Date": day, "Category": "Dining", "Amount": amount, "Type": "Expense", "Description": name} for day, amount, name in big])


def test_the_overview_opens_with_what_you_have_what_you_saved_and_what_needs_a_look(client, db, logged_in):
    save_transactions(db, logged_in, unusual(3))
    page = dashboard(client)
    opening = page[page.index("You have</h1>"):page.index('id="transactions"')]
    figures = re.findall(r'<p class="fig (f\d)[^"]*"[^>]*>([^<]+)</p>', opening)
    # 90,000 in; 1,100 of snacks and 21,000 of parties out. June has no income, so it overspent.
    assert figures == [("f1", "₹67,900"), ("f2", "−₹22,100"), ("f3", "₹9,000")]
    assert "You overspent in Jun 2026" in opening and "Your bank's own balance may differ." in opening
    assert "WEDDING DINNER, 13 Jun 2026: 90×" in opening and "2 more</summary>" in opening
    assert [html.unescape(name) for name in re.findall(r'<li>.*?<a class="link"[^>]*>([^<]+)</a>', opening)] == ["BUFFET", "PARTY"]
    entry = client.get(re.search(r'href="(/transactions/\d+)">See the entry', opening).group(1), follow_redirects=True).get_data(as_text=True)
    assert 'class="ring">9,000<' in entry


def test_one_or_no_unusual_payment_needs_no_list_of_more(client, db, logged_in):
    save_transactions(db, logged_in, unusual(1))
    page = dashboard(client)
    assert "One payment needs a look" in page and "more</summary>" not in page
    db.execute("DELETE FROM transactions WHERE amount > 4000 AND type = 'Expense'")
    db.execute("DELETE FROM user_insights")
    db.commit()
    page = dashboard(client)
    assert "Nothing needs a look" in page and 'class="fig f3' not in page


def test_many_unusual_payments_are_counted_in_full_but_not_all_listed(client, db, logged_in):
    snacks = [{"Date": f"2026-06-{n % 28 + 1:02d}", "Category": "Dining", "Amount": 100.0, "Type": "Expense", "Description": f"SNACK {n}"} for n in range(60)]
    parties = [{"Date": f"2026-06-{n + 1:02d}", "Category": "Dining", "Amount": 5000.0 + n, "Type": "Expense", "Description": f"PARTY {n}"} for n in range(25)]
    save_transactions(db, logged_in, pd.DataFrame(snacks + parties))
    page = dashboard(client)
    assert "25 payments need a look" in page and "24 more</summary>" in page
    odd = re.search(r'<ul class="odd-list">.*?</ul>', page, re.S).group(0)
    assert re.findall(r">(PARTY \d+)</a>", odd) == [f"PARTY {n}" for n in range(23, 13, -1)]  # the ten after the biggest
    assert "And 14 smaller ones, each marked on its own entry." in page


def test_the_last_entries_show_money_in_as_well_as_out(client, db, logged_in):
    save_transactions(db, logged_in, pd.DataFrame([
        {"Date": "2026-06-01", "Category": "Rent", "Amount": 20000.0, "Type": "Expense", "Description": "RENT"},
        {"Date": "2026-06-02", "Category": "Salary", "Amount": 80000.0, "Type": "Income", "Description": "SALARY ACME"}]))
    page = dashboard(client)
    last = page[page.index('id="transactionsTable"'):]
    assert re.search(r'class="n out">(?:<[^>]+>)?20,000<', last) and re.search(r'class="n inn">80,000<', last)


def test_empty_sections_say_what_to_do_next(client, db, logged_in):
    save_transactions(db, logged_in, months_of(netflix=None))
    page = dashboard(client)
    assert "No savings goals yet" in page and 'href="/goals/new"' in page
    assert "No recurring payments found yet" in page and "Import a statement" in page


def test_a_recurring_payment_shows_when_it_was_last_paid_and_can_be_dismissed(client, db, logged_in):
    save_transactions(db, logged_in, months_of())
    page = dashboard(client)
    assert 'id="recurring"' in page and "Last paid" in page and "5 Oct 2026" in page
    fields = form_fields(page, "/recurring/dismiss")
    client.post("/recurring/dismiss", data=fields)
    page = dashboard(client)
    assert "1 dismissed" in page and "You dismissed every recurring payment" in page
    client.post("/recurring/restore", data=form_fields(page, "/recurring/restore"))
    assert get_dismissed(db, logged_in) == set()


def test_restore_after_a_price_change_sends_back_what_was_stored(client, db, logged_in):
    save_transactions(db, logged_in, months_of(netflix=669.0))
    payee = form_fields(dashboard(client), "/recurring/dismiss")["payee"]
    dismiss_recurring(db, logged_in, payee, 30, 64900)  # dismissed when it cost ₹649
    fields = form_fields(dashboard(client), "/recurring/restore")
    assert fields["amount_paise"] == "64900"
    client.post("/recurring/restore", data=fields)
    assert get_dismissed(db, logged_in) == set()


def test_goals_show_the_shared_savings_note_and_undo_is_offered_once(client, db, logged_in):
    save_transactions(db, logged_in, months_of())
    client.post("/goals/new", data={"name": "Goa trip", "target": "60000", "target_date": NEXT_YEAR,
                                    "csrf_token": csrf_token(client, "/goals/new")})
    page = dashboard(client)
    assert "Goa trip" in page and "Added Goa trip." in page
    assert "Each date assumes all your savings go to that goal." in page

    goal_id = re.search(r'action="/goals/(\d+)/delete"', page).group(1)
    client.post(f"/goals/{goal_id}/delete", data={"csrf_token": csrf_token(client, "/goals/new")})
    page = dashboard(client)
    assert "Deleted Goa trip." in page and "No savings goals yet" in page
    undo = form_fields(page, "/goals/undo")
    assert "Deleted Goa trip." not in dashboard(client)  # shown once
    client.post("/goals/undo", data=undo)
    assert "Undone: Goa trip is back." in dashboard(client)


def test_a_goal_added_before_any_import_still_shows(client, db, logged_in):
    client.post("/goals/new", data={"name": "Bike", "target": "90000", "target_date": NEXT_YEAR,
                                    "csrf_token": csrf_token(client, "/goals/new")})
    page = dashboard(client)
    assert "Bike" in page and "No transactions yet" in page and 'id="recurring"' not in page


def test_spending_more_than_you_earn_is_said_plainly(client, db, logged_in):
    months = months_of()
    save_transactions(db, logged_in, months.assign(Amount=months["Amount"].where(months["Type"] == "Expense", 100.0)))
    page = dashboard(client)
    assert "more than you earn in an average month" in page and "You save about" not in page


def test_dismiss_is_named_once_for_screen_readers(client, db, logged_in):
    save_transactions(db, logged_in, months_of())
    page = dashboard(client)
    payee = form_fields(page, "/recurring/dismiss")["payee"]
    assert f'Dismiss<span class="sr-only"> {payee}</span>' in page


def test_sidebar_and_command_menu_link_both_sections(client, db, logged_in):
    save_transactions(db, logged_in, months_of())
    page = dashboard(client)
    assert 'href="/dashboard#goals"' in page and 'href="/dashboard#recurring"' in page
    assert '"Savings goals"' in page and '"Recurring payments"' in page and '"Add a savings goal"' in page
