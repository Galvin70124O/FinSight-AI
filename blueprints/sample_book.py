"""The landing page's sample passbook: the bundled sample data through the same code as a real account's pages. It
never touches the database."""
from __future__ import annotations

import os
from datetime import date
from functools import lru_cache

import pandas as pd
from flask import current_app, url_for

from blueprints.transactions import entry_marks, ledger_entry, month_label, places, signed
from ml.pipeline import compute_insights
from ml.recurring import from_json
from utils import build_dashboard_payload, clean_transaction_dataframe, shift_to_recent_months

ENTRIES_SHOWN = 11  # as tall as the cover beside it; the rest of the month is one line with its totals


@lru_cache(maxsize=1)
def _book(path: str, today: date) -> dict:
    """Worked out once a day in each process: `today` is only here to make yesterday's copy stale."""
    df = clean_transaction_dataframe(shift_to_recent_months(pd.read_csv(path), today)).sort_values("Date", kind="stable", ignore_index=True)
    df["Id"] = df.index + 1
    insights = compute_insights(df)
    marks = entry_marks(insights, {"shown": [{"series": from_json(series), "key": None} for series in insights["recurring"]]})
    months, balance = {}, 0.0
    for row in df.to_dict("records"):
        entry = ledger_entry({"id": row["Id"], "date": str(row["Date"])[:10], "description": row["Description"], "category": row["Category"],
                              "amount": row["Amount"], "type": row["Type"]}, None, marks)
        month = months.setdefault(entry["date"][:7], {"brought": balance, "entries": [], "money_in": 0.0, "money_out": 0.0})
        balance += signed(entry)
        month["entries"].append({**entry, "balance": balance})
        month["money_in" if entry["type"] == "Income" else "money_out"] += entry["amount"]
        month["carried"] = balance
    entries = [entry for month in months.values() for entry in month["entries"]]
    odd = max((e for e in entries if "odd" in e), key=lambda e: e["amount"])
    repeats = next(e for e in months[odd["date"][:7]]["entries"] if "repeats" in e)
    marked = [{**entry, "id": f"m{entry['id']}"} for entry in (odd, repeats)]  # shown a second time, so they need ids of their own
    return {"months": months, "count": len(entries), "first": entries[0]["date"], "last": entries[-1]["date"], "marked": marked,
            "payload": build_dashboard_payload(df, insights), "places": places([f for e in entries for f in (e["amount"], e["balance"])])}


def sample_book(month: str) -> dict:
    """The sample opened at `month`, or at the month of its unusual payment when it has no such month."""
    book = _book(os.path.join(current_app.config["DATASET_DIR"], "sample_transactions.csv"), date.today())
    month = month if month in book["months"] else book["marked"][0]["date"][:7]
    opened = book["months"][month]
    return {**book, "month": month, "label": month_label(month), "opened": opened, "shown": opened["entries"][:ENTRIES_SHOWN],
            "more": len(opened["entries"][ENTRIES_SHOWN:]),
            "tabs": [{"month": key, "year": key[:4], "name": month_label(key, short=True)[:3],
                      "url": url_for("main.index", month=key, _anchor="sample")} for key in book["months"]]}
