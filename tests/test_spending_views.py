import re
from datetime import date

import pandas as pd

from conftest import csrf_token
from utils import build_dashboard_payload

ROWS = [
    {"Date": "2024-11-05", "Category": "Food", "Amount": 1000.0, "Type": "Expense", "Description": "a"},
    {"Date": "2024-12-05", "Category": "Food", "Amount": 2000.0, "Type": "Expense", "Description": "b"},
    {"Date": "2025-01-05", "Category": "Food", "Amount": 4000.0, "Type": "Expense", "Description": "c"},
    {"Date": "2025-02-05", "Category": "Food", "Amount": 125000.0, "Type": "Expense", "Description": "d"},
]


def test_each_range_has_its_own_view(app):
    with app.app_context():
        views = build_dashboard_payload(pd.DataFrame(ROWS))["charts"]["spending_views"]

    assert views["month"]["x"] == ["Nov 2024", "Dec 2024", "Jan 2025", "Feb 2025"]
    assert views["quarter"]["x"] == ["Q4 2024", "Q1 2025"]
    assert views["quarter"]["y"] == [3000.0, 129000.0]
    assert views["year"]["x"] == ["2024", "2025"]
    assert views["quarter"]["customdata"][1] == ["₹1,29,000", 2]
    assert views["year"]["axis_title"] == "Year"
    assert views["year"]["ticktext"][0] == "₹0"


def test_each_view_totals_spending_per_range(app):
    with app.app_context():
        views = build_dashboard_payload(pd.DataFrame(ROWS))["charts"]["spending_views"]

    assert views["month"]["y"] == [1000.0, 2000.0, 4000.0, 125000.0]
    assert views["year"]["y"] == [3000.0, 129000.0]
    assert [count for _, count in views["month"]["customdata"]] == [1, 1, 1, 1]


def test_dashboard_embeds_views_for_the_buttons(client, logged_in):
    page = client.post("/demo-data", data={"csrf_token": csrf_token(client, "/dashboard")}, follow_redirects=True)
    html = page.get_data(as_text=True)

    assert 'id="spendingChart"' in html
    for range_name in ("month", "quarter", "year"):
        assert f'data-range="{range_name}"' in html

    # Each range is its own chart with its numbers in a table; the buttons only choose which one shows.
    charts = dict(re.findall(r'data-spending="(\w+)"[^>]*>(.*?)</table>', html, re.S))
    rows = {name: re.findall(r"<tr><td>([^<]*)</td>", chart) for name, chart in charts.items()}
    # The sample data ends last month, whatever today is.
    last_month = pd.Period(date.today(), "M") - 1
    assert rows["month"][-2:] == [last_month.strftime("%b %Y"), f"{(last_month + 1).strftime('%b %Y')} (forecast)"]
    assert len(rows["month"]) == 8 + 1
    assert rows["year"][-1] == str(last_month.year)
    assert [name for name in charts if f'data-spending="{name}" hidden' in html] == ["quarter", "year"]


def test_empty_dashboard_has_no_range_buttons(client, logged_in):
    html = client.get("/dashboard").get_data(as_text=True)
    assert 'data-range="quarter"' not in html
