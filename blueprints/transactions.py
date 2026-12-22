"""The passbook's ledger: every entry with its running balance, one month at a time and one page at a time, so an
account's rows are never all loaded. Every query is scoped to the signed-in user."""
from __future__ import annotations

import re
from datetime import date
from typing import NamedTuple

from flask import Blueprint, abort, redirect, render_template, request, session, url_for

from blueprints.recurring import recurring_section
from database import get_db
from ml.categorise import CATEGORIES
from models import LEDGER_SHOW, LEDGER_SORT, entry_place, ledger_rows, month_ids, month_totals
from utils import group_digits, inr_axis

transactions_bp = Blueprint("transactions", __name__, url_prefix="/transactions")

PAGE_SIZE = 50  # entries on one page of a month
LAST_ENTRIES = 5  # shown on the overview
MORE_ODD = 10  # unusual entries listed under the biggest one; the overview says how many are left
_MONTH = re.compile(r"[1-9][0-9]{3}-(0[1-9]|1[0-2])")
SHOW = {"all": "All", "out": "Out", "in": "In", "marked": "Marked"}
SORT = {"old": "Oldest", "new": "Newest", "large": "Largest", "small": "Smallest"}
BY_DATE = ("old", "new")  # the only orders in which a running balance means anything


class View(NamedTuple):
    """What the page's address asks for. Built only by read_view(), so every value is one the page knows."""
    month: str = ""  # "" is the latest month
    show: str = "all"
    sort: str = "old"
    page: int = 1


@transactions_bp.before_request
def _signed_in():
    from blueprints.main import require_login  # imported here: main imports this module's helpers
    return require_login()


def read_view(values) -> View:
    """The view in a query string or a form's hidden fields; anything the page would not write is ignored."""
    month, show, sort = values.get("month", ""), values.get("show", ""), values.get("sort", "")
    return View(month if _MONTH.fullmatch(month) else "", show if show in SHOW else "all", sort if sort in SORT else "old",
                min(max(values.get("page", 1, type=int), 1), 10**6))


def view_url(view: View, anchor: str | None = None) -> str:
    """The page's address, spelled from known values only and without the defaults."""
    parts = {key: value for key, value in view._asdict().items() if value != View._field_defaults[key]}
    return url_for("transactions.month_page", _anchor=anchor, **parts)


def month_label(month: str, short: bool = False) -> str:
    return f"{date.fromisoformat(f'{month}-01'):{'%b' if short else '%B'} %Y}"


def month_links(months: list[dict], view: View = View()) -> list[dict]:
    """The month tabs, oldest first. A filter and an order stay on while pages turn."""
    return [{"month": m["month"], "year": m["month"][:4], "name": month_label(m["month"], short=True)[:3],
             "url": view_url(view._replace(month=m["month"], page=1))} for m in months]


def entry_marks(insights: dict, recurring: dict) -> dict[int, dict]:
    """Which entries carry a mark: {id: {"odd": why it is unusual} or {"repeats": its series and key}}. Dismissed
    series are already out of `recurring["shown"]`."""
    marks: dict[int, dict] = {}
    for item in recurring["shown"]:
        for transaction_id in item["series"].ids:
            marks.setdefault(transaction_id, {})["repeats"] = item
    for odd in insights["anomalies"]:
        marks.setdefault(odd["id"], {})["odd"] = {**odd, "times": times_usual(odd["ratio"])}
    return marks


def times_usual(ratio: float | None) -> str:
    return "Unusual" if not ratio else f"{group_digits(f'{ratio:.0f}') if ratio >= 10 else ratio}× usual"


def ledger_entry(row, balance: float | None, marks: dict[int, dict]) -> dict:
    return {"id": row["id"], "date": row["date"], "description": row["description"], "category": row["category"],
            "amount": float(row["amount"]), "type": row["type"], "balance": balance, **marks.get(row["id"], {})}


def signed(entry: dict) -> float:
    return entry["amount"] if entry["type"] == "Income" else -entry["amount"]


def places(figures) -> int:
    """2 when any of the figures has paise, so a column of them lines up; else 0."""
    return 2 if any(round(figure, 2) != round(figure) for figure in figures) else 0


def _month(months: list[dict], month: str) -> dict:
    """The month asked for. One without entries opens and closes with whatever was carried into it."""
    found = next((m for m in months if m["month"] == month), None)
    if found:
        return found
    carried = next((m["carried"] for m in reversed(months) if m["month"] < month), 0.0)
    return {"month": month, "entries": 0, "entries_in": 0, "money_in": 0.0, "money_out": 0.0, "brought": carried, "carried": carried}


def _flow(months: list[dict]) -> tuple[dict, dict]:
    """The money in and out chart: every month from the first to the last, those without entries at 0."""
    by_month = {m["month"]: m for m in months}
    first, last = (int(m["month"][:4]) * 12 + int(m["month"][5:]) - 1 for m in (months[0], months[-1]))
    keys = [f"{n // 12:04d}-{n % 12 + 1:02d}" for n in range(first, last + 1)]
    flow = {"labels": [month_label(key, short=True) for key in keys],
            "income": [by_month[key]["money_in"] if key in by_month else 0.0 for key in keys],
            "expense": [by_month[key]["money_out"] if key in by_month else 0.0 for key in keys]}
    return flow, inr_axis(max(flow["income"] + flow["expense"]))


def _page(db, user_id: int, month: dict, view: View, marks: dict[int, dict]) -> dict:
    """One page of the month: its entries and, when every entry is listed by date, the balance they carry."""
    marked = [i for i in month_ids(db, user_id, view.month, view.sort) if i in marks] if view.show == "marked" else None
    total = {"all": month["entries"], "in": month["entries_in"], "out": month["entries"] - month["entries_in"],
             "marked": len(marked or ())}[view.show]
    pages = max(1, -(-total // PAGE_SIZE))
    number = min(view.page, pages)
    start = (number - 1) * PAGE_SIZE
    if marked is not None:  # at most one page of ids goes into the query
        ids = marked[start:start + PAGE_SIZE]
        rows = ledger_rows(db, user_id, view.month, "all", view.sort, PAGE_SIZE, 0, ids) if ids else []
    else:
        rows = ledger_rows(db, user_id, view.month, view.show, view.sort, PAGE_SIZE, start)
    entries = [ledger_entry(row, month["brought"] + float(row["moved"]), marks) for row in rows]
    whole = view.show == "all" and view.sort in BY_DATE
    brought, carried = month["brought"], month["carried"]
    if whole and entries:
        oldest, latest = (entries[0], entries[-1]) if view.sort == "old" else (entries[-1], entries[0])
        brought, carried = oldest["balance"] - signed(oldest), latest["balance"]
    figures = [e["amount"] for e in entries] + ([e["balance"] for e in entries] + [brought, carried] if whole else [])
    return {"entries": entries, "whole": whole, "brought": brought, "carried": carried, "total": total, "number": number,
            "pages": pages, "places": places(figures + ([month["money_in"], month["money_out"]] if whole else []))}


def overview_pages(db, user_id: int, transactions: list, insights: dict, recurring: dict) -> dict:
    """What the overview shows from the ledger: the month tabs, the last entries with their balances, and the
    unusual ones, biggest first. `transactions` is the overview's own list, newest first."""
    months, marks = month_totals(db, user_id), entry_marks(insights, recurring)
    balance, last = months[-1]["carried"], []
    for row in transactions[:LAST_ENTRIES]:
        last.append(ledger_entry(row, balance, marks))
        balance -= signed(last[-1])
    odd = [{**item, "times": times_usual(item["ratio"]), "url": url_for("transactions.entry", transaction_id=item["id"])}
           for item in sorted(insights["anomalies"], key=lambda item: -item["amount"])]
    return {"tabs": month_links(months), "last": last[::-1], "places": places([figure for e in last for figure in (e["amount"], e["balance"])]),
            "first_entry": transactions[-1]["date"], "latest_entry": transactions[0]["date"], "latest_month": month_label(months[-1]["month"]),
            "odd": odd[:1 + MORE_ODD], "odd_count": len(odd)}


@transactions_bp.route("")
def month_page():
    from blueprints.main import _own_categories, current_insights  # imported here: see _signed_in
    db, user_id = get_db(), session["user_id"]
    months = month_totals(db, user_id)
    if not months:
        return render_template("transactions.html", months=[])
    view = read_view(request.args)
    view = view._replace(month=view.month or months[-1]["month"])
    month = _month(months, view.month)
    insights = current_insights(db, user_id)
    recurring = recurring_section(db, user_id, insights)
    page = _page(db, user_id, month, view, entry_marks(insights, recurring))
    view = view._replace(page=page["number"])
    flow, axis = _flow(months)
    before = [m["month"] for m in months if m["month"] < view.month]
    after = [m["month"] for m in months if m["month"] > view.month]
    return render_template(
        "transactions.html", months=month_links(months, view), month=month, view=view, page=page, flow=flow, axis=axis,
        label=month_label(view.month), short_label=month_label(view.month, short=True), recurring=recurring,
        filters=[(name, view_url(view._replace(show=key, page=1)), key == view.show) for key, name in SHOW.items()],
        sorts=[(name, view_url(view._replace(sort=key, page=1)), key == view.sort) for key, name in SORT.items()],
        everything=view_url(View(month=view.month)),
        earlier=(month_label(before[-1]), view_url(view._replace(month=before[-1], page=1))) if before else None,
        later=(month_label(after[0]), view_url(view._replace(month=after[0], page=1))) if after else None,
        turn=[(n, view_url(view._replace(page=n))) for n in (view.page - 1, view.page + 1)],
        categories=CATEGORIES, own_categories=_own_categories(db, user_id),
    )


@transactions_bp.route("/<int(max=9223372036854775807):transaction_id>")  # the largest id a database can hold
def entry(transaction_id: int):
    """Where one entry is written: its month, the page it falls on, and the line itself."""
    place = entry_place(get_db(), session["user_id"], transaction_id)
    if place is None:  # someone else's entry looks exactly like a missing one
        abort(404)
    month, before = place
    return redirect(view_url(View(month=month, page=before // PAGE_SIZE + 1), anchor=f"t{transaction_id}"))


assert set(SORT) == set(LEDGER_SORT) and set(SHOW) == set(LEDGER_SHOW) | {"marked"}  # every choice has its SQL
