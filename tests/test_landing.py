"""The landing page's sample passbook: the bundled sample data through the app's own ledger, with nobody signed in."""
import re
from datetime import date

import pandas as pd

from conftest import csrf_token

LAST_MONTH = pd.Period(date.today(), "M") - 1  # the sample always ends last month


def landing(client, query: str = "") -> str:
    page = client.get(f"/{query}")
    assert page.status_code == 200
    return page.get_data(as_text=True)


def sample(page: str) -> str:
    return page[page.index('id="sample"'):page.index("</section>", page.index('id="sample"'))]


def test_it_opens_on_the_month_with_the_unusual_payment_and_rings_it(client):
    page = landing(client)
    assert "The passbook that explains itself" in page and "made-up" in sample(page)
    [ringed] = re.findall(r'<span class="ring">([^<]+)</span>', sample(page))
    assert ringed == "46,999" and "18× usual" in sample(page)


def test_a_month_tab_opens_that_month_and_an_unknown_one_changes_nothing(client):
    page = landing(client, f"?month={LAST_MONTH}")
    assert LAST_MONTH.strftime("%B %Y") in sample(page) and "Lunch with friends" not in sample(page)  # past the first entries shown
    assert re.search(r'aria-current="page">\w{3} <small>', page)
    for query in ("?month=1999-01", "?month=%3Cscript%3E", "?month="):
        assert "46,999" in sample(landing(client, query))


def test_the_sample_balance_is_the_one_the_sample_account_ends_on(client, logged_in, app):
    closing = re.search(r'Carried forward.*?class="n bal">([^<]+)<', sample(landing(app.test_client(), f"?month={LAST_MONTH}")), re.S).group(1)
    overview = client.post("/demo-data", data={"csrf_token": csrf_token(client, "/dashboard")}, follow_redirects=True).get_data(as_text=True)
    assert f">₹{closing}</p>" in overview


def test_the_sample_offers_nothing_that_would_change_data(client):
    page = landing(client)
    assert "<form" not in page and "<select" not in page and "csrf_token" not in page
    assert 'href="/register"' in page and 'href="/login"' in page


def test_a_signed_in_visitor_still_gets_the_overview(client, logged_in):
    assert "No transactions yet" in landing(client) and "Sample account" not in landing(client)
