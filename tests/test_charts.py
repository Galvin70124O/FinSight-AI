import json
import re

import pandas as pd
from flask import render_template_string

from utils import build_dashboard_payload

ROWS = [
    {"Date": f"2025-0{m}-05", "Category": "Food", "Amount": 1000.0 + m * 100, "Type": "Expense", "Description": "x"}
    for m in range(1, 7)
] + [{"Date": "2025-06-01", "Category": "Salary", "Amount": 9000.0, "Type": "Income", "Description": "pay"}]

FORECAST = {"enough_data": True, "month": "Jul 2025", "predicted": 1700.0, "low": 1500.0, "high": 1900.0}


def charts(app, forecast=FORECAST):
    with app.app_context():
        return build_dashboard_payload(pd.DataFrame(ROWS), {"forecast": forecast})["charts"]


def draw(app, macro, *args):
    with app.test_request_context():
        return render_template_string("{% from '_charts.html' import " + macro + " %}{{ " + macro + "(*args) }}", args=args)


def month_chart(app, forecast=FORECAST):
    return draw(app, "spending_chart", {"month": charts(app, forecast)["spending_views"]["month"]}, forecast)


def test_charts_are_plain_json_not_html(app):
    data = charts(app)
    assert json.loads(json.dumps(data)) == data


def test_the_forecast_is_drawn_from_its_low_to_its_high_after_the_last_month(app):
    html = month_chart(app)

    assert re.findall(r'data-say="(\w+ \d+): ', html)[-2:] == ["Jun 2025", "Jul 2025"]
    assert "Jul 2025: about ₹1,700, most likely ₹1,500 to ₹1,900" in html
    # The chart is 4% taller than its highest point: 1500, and 1900 - 1500, out of 1976. The line sits half way up the range.
    assert '<span class="rng" style="bottom: 75.91%; height: 20.24%"><i style="bottom: 50.0%"></i></span>' in html


def test_month_axis_is_tall_enough_for_the_range(app):
    month = charts(app)["spending_views"]["month"]
    assert max(month["tickvals"]) >= FORECAST["high"]


def test_no_range_without_a_forecast(app):
    html = month_chart(app, {"enough_data": False})
    assert 'class="rng"' not in html and "Expected range" not in html
    assert html.count('class="b out one"') == 6


def test_money_in_and_out_are_a_pair_of_bars_for_each_month(app):
    flow = {"labels": ["May 2025", "Jun 2025"], "income": [0.0, 9000.0], "expense": [1500.0, 1600.0]}
    html = draw(app, "flow_chart", flow, charts(app)["flow_axis"])

    bars = [(kind.strip(), height) for kind, height in re.findall(r'<i class="b ([\w ]*)" style="height: ([\d.]+)%">', html)]
    assert bars == [("zero", "0.0"), ("out", "16.03"), ("", "96.15"), ("out", "17.09")]  # money in, then money out
    assert "Jun 2025: ₹9,000 in, ₹1,600 out, ₹7,400 saved" in html
    assert "May 2025: ₹0 in, ₹1,500 out, ₹1,500 overspent" in html
