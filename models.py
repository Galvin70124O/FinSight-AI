from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from database import IntegrityError, lock_user_writes
from ml.categorise import merchant_key


@dataclass
class User:
    """User model used for authentication and account representation."""

    id: int | None
    username: str
    email: str
    password_hash: str

    @classmethod
    def from_row(cls, row: Any) -> "User":
        return cls(
            id=row["id"],
            username=row["username"],
            email=row["email"],
            password_hash=row["password_hash"],
        )


def transaction_signature(date_value: Any, amount: Any, transaction_type: Any, description: Any) -> tuple[str, float, str, str]:
    """Create a stable signature for transaction deduplication.

    The category is left out on purpose: it can be filled in automatically or
    corrected, so the same bank row may arrive with a different category.
    """
    if hasattr(date_value, "date"):
        normalized_date = date_value.date().isoformat()
    else:
        normalized_date = str(date_value).strip()

    normalized_amount = round(float(amount), 2)
    normalized_type = str(transaction_type or "Expense").strip().title()
    normalized_description = " ".join(str(description or "").split()).lower()
    return (normalized_date, normalized_amount, normalized_type, normalized_description)


def create_user(db, username: str, email: str, password: str) -> int:
    """Persist a new user with a hashed password."""
    password_hash = generate_password_hash(password)
    row = db.execute(
        "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?) RETURNING id",
        (username, email, password_hash),
    ).fetchone()
    db.commit()
    return row[0]


def get_user_by_username(db, username: str) -> User | None:
    """Retrieve a user by username."""
    row = db.execute(
        "SELECT id, username, email, password_hash FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    return User.from_row(row) if row is not None else None


def get_user_by_email(db, email: str) -> User | None:
    """Retrieve a user by email."""
    row = db.execute(
        "SELECT id, username, email, password_hash FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    return User.from_row(row) if row is not None else None


def verify_password(user: User, password: str) -> bool:
    """Validate a password against the stored hash."""
    return check_password_hash(user.password_hash, password)


def imported_signatures(db, user_id: int) -> set[tuple[str, float, str, str]]:
    """Duplicate-check signatures of every transaction the user already has."""
    rows = db.execute("SELECT date, amount, type, description FROM transactions WHERE user_id = ?", (user_id,)).fetchall()
    return {transaction_signature(row["date"], row["amount"], row["type"], row["description"]) for row in rows}


def save_transactions(db, user_id: int, transactions_df, source_file: str | None = None) -> int:
    """Insert cleaned transaction rows into the database without duplicates."""
    lock_user_writes(db, user_id)  # before reading: a second save of the same file waits, then skips these rows
    existing_keys = imported_signatures(db, user_id)

    new_rows = []
    for row in transactions_df.to_dict("records"):
        transaction_date = row["Date"].date().isoformat() if hasattr(row["Date"], "date") else str(row["Date"])
        payload = (transaction_date, str(row["Category"]), float(row["Amount"]), str(row["Type"]), str(row["Description"]), source_file or "")
        signature = transaction_signature(payload[0], payload[2], payload[3], payload[4])
        if signature in existing_keys:
            continue
        existing_keys.add(signature)
        new_rows.append((user_id, *payload, merchant_key(payload[4])))

    # One batch: a 2 MB file is ~30,000 rows, and one statement per row is ~30,000 round trips to Postgres.
    if new_rows:
        db.executemany(
            """
            INSERT INTO transactions (user_id, date, category, amount, type, description, source_file, merchant_key)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            new_rows,
        )
    db.commit()
    return len(new_rows)


def get_user_transactions(db, user_id: int):
    """Fetch transactions for a user sorted by most recent first."""
    return db.execute(
        """
        SELECT id, user_id, date, category, amount, type, description, source_file, created_at, merchant_key
        FROM transactions
        WHERE user_id = ?
        ORDER BY date DESC, id DESC
        """,
        (user_id,),
    ).fetchall()


# What a ledger page may list and in which order. The keys come from its address; the SQL never does.
LEDGER_SHOW = {"all": "", "out": "WHERE type = 'Expense'", "in": "WHERE type = 'Income'"}
LEDGER_SORT = {"old": "date, id", "new": "date DESC, id DESC", "large": "amount DESC, date, id", "small": "amount, date, id"}


def month_totals(db, user_id: int) -> list[dict[str, Any]]:
    """Every month that has entries, oldest first: how many, money in and out, and the balance it opened and
    closed with. The balance counts from the user's first entry; no opening balance is stored."""
    rows = db.execute(
        """
        SELECT SUBSTR(date, 1, 7) AS month, COUNT(*) AS entries, SUM(CASE WHEN type = 'Income' THEN 1 ELSE 0 END) AS entries_in,
               SUM(CASE WHEN type = 'Income' THEN amount ELSE 0 END) AS money_in, SUM(CASE WHEN type = 'Income' THEN 0 ELSE amount END) AS money_out
        FROM transactions WHERE user_id = ? GROUP BY SUBSTR(date, 1, 7) ORDER BY month
        """,
        (user_id,),
    ).fetchall()
    months, balance = [], 0.0
    for row in rows:
        brought, balance = balance, balance + float(row["money_in"]) - float(row["money_out"])
        months.append({"month": row["month"], "entries": int(row["entries"]), "entries_in": int(row["entries_in"]),
                       "money_in": float(row["money_in"]), "money_out": float(row["money_out"]), "brought": brought, "carried": balance})
    return months


def _month_range(month: str) -> tuple[str, str]:
    return f"{month}-01", f"{month}-31"  # stored dates are ISO text, so they compare as text


def ledger_rows(db, user_id: int, month: str, show: str, sort: str, limit: int, offset: int, ids: list[int] | None = None) -> list:
    """One page of a month's entries. "moved" is what the month had added to the balance once that entry was in,
    added up over the whole month by date before anything is filtered, sorted or cut into pages."""
    where = f"WHERE id IN ({', '.join('?' * len(ids))})" if ids is not None else LEDGER_SHOW[show]
    return db.execute(
        f"""
        SELECT id, date, description, category, amount, type, moved FROM (
            SELECT id, date, description, category, amount, type,
                   SUM(CASE WHEN type = 'Income' THEN amount ELSE -amount END) OVER (ORDER BY date, id) AS moved
            FROM transactions WHERE user_id = ? AND date >= ? AND date <= ?
        ) AS month_rows {where} ORDER BY {LEDGER_SORT[sort]} LIMIT ? OFFSET ?
        """,
        (user_id, *_month_range(month), *(ids or ()), limit, offset),
    ).fetchall()


def month_ids(db, user_id: int, month: str, sort: str) -> list[int]:
    """The ids of a month's entries in the order asked for, to page through the marked ones."""
    rows = db.execute(f"SELECT id FROM transactions WHERE user_id = ? AND date >= ? AND date <= ? ORDER BY {LEDGER_SORT[sort]}",
                      (user_id, *_month_range(month))).fetchall()
    return [row["id"] for row in rows]


def entry_place(db, user_id: int, transaction_id: int) -> tuple[str, int] | None:
    """(month, how many of its entries come before this one by date); None unless it is this user's."""
    row = db.execute("SELECT date FROM transactions WHERE id = ? AND user_id = ?", (transaction_id, user_id)).fetchone()
    if row is None:
        return None
    month = row["date"][:7]
    before = db.execute(
        "SELECT COUNT(*) AS n FROM transactions WHERE user_id = ? AND date >= ? AND (date < ? OR (date = ? AND id < ?))",
        (user_id, _month_range(month)[0], row["date"], row["date"], transaction_id),
    ).fetchone()
    return month, int(before["n"])


def get_cached_insights(db, user_id: int) -> dict | None:
    """Return the insights stored for a user, or None if they were never computed."""
    row = db.execute("SELECT payload FROM user_insights WHERE user_id = ?", (user_id,)).fetchone()
    return json.loads(row["payload"]) if row is not None else None


def save_insights(db, user_id: int, insights: dict) -> None:
    """Store a user's computed insights, replacing any previous ones."""
    db.execute(
        """
        INSERT INTO user_insights (user_id, computed_at, payload) VALUES (?, ?, ?)
        ON CONFLICT (user_id) DO UPDATE SET computed_at = excluded.computed_at, payload = excluded.payload
        """,
        (user_id, datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps(insights)),
    )
    db.commit()


def clear_insights(db, user_id: int) -> None:
    """Drop a user's cached insights; the overview recomputes them on its next visit. Cheaper than recomputing
    after every category change (about a second for a 31,000-row account)."""
    db.execute("DELETE FROM user_insights WHERE user_id = ?", (user_id,))
    db.commit()


def get_user_categories(db, user_id: int, limit: int = 20) -> list[str]:
    """The user's most used categories, most used first, without the blank placeholder."""
    rows = db.execute(
        """
        SELECT category FROM transactions WHERE user_id = ? AND category <> 'Uncategorized'
        GROUP BY category ORDER BY COUNT(*) DESC, category LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    return [row["category"] for row in rows]


def claim_import_token(db, user_id: int, token: str) -> bool:
    """Mark one reviewed import as saved; False if it already was (a double tap or a resubmitted form).

    Not committed here: the caller's save commits the token together with the rows, and a
    second request with the same token waits on the first one's lock, then fails.
    """
    now = datetime.now(timezone.utc)
    # A review form expires after an hour, so day-old tokens can never come back.
    db.execute("DELETE FROM import_tokens WHERE created_at < ?", ((now - timedelta(days=1)).isoformat(timespec="seconds"),))
    try:
        db.execute("INSERT INTO import_tokens (user_id, token, created_at) VALUES (?, ?, ?)", (user_id, token, now.isoformat(timespec="seconds")))
    except IntegrityError:
        db.rollback()
        return False
    return True


# Tries allowed per key kind, and for how long each try counts (and is kept). An address gets more room than a
# username because a hostel or campus network shares one; the per-username limit is the protection that holds.
ATTEMPT_LIMITS = {
    "login-user": (5, timedelta(minutes=15)),
    "login-ip": (30, timedelta(minutes=15)),
    "register-user": (5, timedelta(minutes=15)),
    "register-ip": (10, timedelta(hours=1)),
}


def attempt_wait(db, keys: list[str]) -> int:
    """Seconds until one more try is allowed for every key ("login-ip:203.0.113.5"), 0 when it is allowed now.
    For a limit of 5, the fifth most recent try in the window decides: once it leaves the window, the limit lifts."""
    now = datetime.now(timezone.utc)
    for kind, (_, window) in ATTEMPT_LIMITS.items():
        db.execute("DELETE FROM auth_attempts WHERE key LIKE ? AND attempted_at < ?",
                   (kind + ":%", (now - window).isoformat(timespec="microseconds")))
    db.commit()
    wait = 0.0
    for key in keys:
        limit, window = ATTEMPT_LIMITS[key.split(":", 1)[0]]
        row = db.execute(
            "SELECT attempted_at FROM auth_attempts WHERE key = ? ORDER BY attempted_at DESC LIMIT 1 OFFSET ?", (key, limit - 1)
        ).fetchone()
        if row is not None:
            wait = max(wait, (datetime.fromisoformat(row["attempted_at"]) + window - now).total_seconds())
    return math.ceil(wait)


def record_attempt(db, keys: list[str]) -> None:
    """Count one try against each key. Kept in the database so every worker process sees the same count."""
    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")  # one width, so the text sorts by time
    db.executemany("INSERT INTO auth_attempts (key, attempted_at) VALUES (?, ?)", [(key, now) for key in keys])
    db.commit()


def clear_attempts(db, key: str) -> None:
    db.execute("DELETE FROM auth_attempts WHERE key = ?", (key,))
    db.commit()


def get_category_overrides(db, user_id: int) -> dict[str, str]:
    """The categories this user chose for merchants, by merchant key."""
    rows = db.execute("SELECT merchant_key, category FROM category_overrides WHERE user_id = ?", (user_id,)).fetchall()
    return {row["merchant_key"]: row["category"] for row in rows}


def _remember(db, user_id: int, merchant_key: str, category: str) -> None:
    """Upsert one correction; the caller commits."""
    db.execute(
        """
        INSERT INTO category_overrides (user_id, merchant_key, category, updated_at) VALUES (?, ?, ?, ?)
        ON CONFLICT (user_id, merchant_key) DO UPDATE SET category = excluded.category, updated_at = excluded.updated_at
        """,
        (user_id, merchant_key, category, datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )


def save_category_overrides(db, user_id: int, overrides: dict[str, str]) -> None:
    """Remember the user's category for each merchant, replacing any earlier choice."""
    for merchant_key, category in overrides.items():
        _remember(db, user_id, merchant_key, category)
    db.commit()


def get_column_mapping(db, user_id: int, header_key: str) -> tuple[list[str], str | None] | None:
    """The column roles this user confirmed for statements with this header row, and the day/month order."""
    row = db.execute(
        "SELECT roles, date_order FROM column_mappings WHERE user_id = ? AND header_key = ?", (user_id, header_key)
    ).fetchone()
    return (json.loads(row["roles"]), row["date_order"]) if row else None


def save_column_mapping(db, user_id: int, header_key: str, roles: list[str], date_order: str | None) -> None:
    """Remember a confirmed mapping for this user: the header row's fingerprint and one role per column only."""
    db.execute(
        """
        INSERT INTO column_mappings (user_id, header_key, roles, date_order, updated_at) VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (user_id, header_key) DO UPDATE SET roles = excluded.roles, date_order = excluded.date_order,
            updated_at = excluded.updated_at
        """,
        (user_id, header_key, json.dumps(roles), date_order, datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )
    db.commit()


def merchant_rows(db, user_id: int, key: str, limit: int | None = None) -> list:
    """This user's transactions from one merchant, newest first."""
    sql = "SELECT id, date, category, amount, type, description FROM transactions WHERE user_id = ? AND merchant_key = ? ORDER BY date DESC, id DESC"
    return db.execute(sql + (" LIMIT ?" if limit else ""), (user_id, key, limit) if limit else (user_id, key)).fetchall()


def _set_category(db, user_id: int, transaction_ids: list[int], category: str) -> int:
    """Set the category of some of this user's rows; the caller commits. Other users' rows are never touched."""
    changed = 0
    for start in range(0, len(transaction_ids), 500):  # well under SQLite's limit on query parameters
        chunk = transaction_ids[start:start + 500]
        cursor = db.execute(
            f"UPDATE transactions SET category = ? WHERE user_id = ? AND id IN ({', '.join('?' * len(chunk))})",
            (category, user_id, *chunk),
        )
        changed += cursor.rowcount
    return changed


def recategorise(db, user_id: int, transaction_ids: list[int], category: str, remember_as: str = "") -> int:
    """Set the category of some of this user's transactions and, given a merchant key, remember it for that
    merchant, all in one commit. Returns how many rows changed."""
    changed = _set_category(db, user_id, transaction_ids, category)
    if remember_as:
        _remember(db, user_id, remember_as, category)
    db.commit()
    return changed


def restore_categories(db, user_id: int, previous: dict[str, list[int]], merchant_key: str = "", previous_override: str | None = None) -> int:
    """Undo a change: give each row its earlier category and, given the merchant whose correction the change
    saved, put that correction back as it was (or remove it if there was none), all in one commit."""
    restored = sum(_set_category(db, user_id, ids, category) for category, ids in previous.items())
    if merchant_key:
        if previous_override is None:
            db.execute("DELETE FROM category_overrides WHERE user_id = ? AND merchant_key = ?", (user_id, merchant_key))
        else:
            _remember(db, user_id, merchant_key, previous_override)
    db.commit()
    return restored


GOAL_COLUMNS = "id, name, target_amount, target_date"


def get_goals(db, user_id: int) -> list[dict[str, Any]]:
    """A user's goals, soonest target date first."""
    rows = db.execute(f"SELECT {GOAL_COLUMNS} FROM goals WHERE user_id = ? ORDER BY target_date, id", (user_id,))
    return [dict(row) for row in rows.fetchall()]


def get_goal(db, user_id: int, goal_id: int) -> dict[str, Any] | None:
    """One goal, only if it belongs to this user."""
    row = db.execute(f"SELECT {GOAL_COLUMNS} FROM goals WHERE id = ? AND user_id = ?", (goal_id, user_id)).fetchone()
    return dict(row) if row is not None else None


def create_goal(db, user_id: int, name: str, target_amount: float, target_date: str) -> int:
    row = db.execute(
        "INSERT INTO goals (user_id, name, target_amount, target_date) VALUES (?, ?, ?, ?) RETURNING id",
        (user_id, name, target_amount, target_date),
    ).fetchone()
    db.commit()
    return row[0]


def update_goal(db, user_id: int, goal_id: int, name: str, target_amount: float, target_date: str) -> bool:
    """False when there is no such goal for this user."""
    changed = db.execute(
        "UPDATE goals SET name = ?, target_amount = ?, target_date = ? WHERE id = ? AND user_id = ?",
        (name, target_amount, target_date, goal_id, user_id),
    ).rowcount
    db.commit()
    return changed > 0


def delete_goal(db, user_id: int, goal_id: int) -> dict[str, Any] | None:
    """Delete one of this user's goals and return what it held, so it can be put back; None if there was none."""
    row = db.execute(
        "DELETE FROM goals WHERE id = ? AND user_id = ? RETURNING name, target_amount, target_date", (goal_id, user_id)
    ).fetchone()
    db.commit()
    return dict(row) if row is not None else None


def get_dismissed(db, user_id: int) -> set[tuple[str, int, int]]:
    """(payee, period in days, typical amount in paise) of every recurring payment this user dismissed."""
    rows = db.execute("SELECT payee, period_days, amount_paise FROM recurring_dismissals WHERE user_id = ?",
                      (user_id,)).fetchall()
    return {(row["payee"], row["period_days"], row["amount_paise"]) for row in rows}


def dismiss_recurring(db, user_id: int, payee: str, period_days: int, amount_paise: int) -> None:
    db.execute(
        "INSERT INTO recurring_dismissals (user_id, payee, period_days, amount_paise) VALUES (?, ?, ?, ?) "
        "ON CONFLICT DO NOTHING",
        (user_id, payee, period_days, amount_paise),
    )
    db.commit()


def restore_recurring(db, user_id: int, payee: str, period_days: int, amount_paise: int) -> None:
    db.execute("DELETE FROM recurring_dismissals WHERE user_id = ? AND payee = ? AND period_days = ? AND amount_paise = ?",
               (user_id, payee, period_days, amount_paise))
    db.commit()


def delete_user(db, user_id: int) -> None:
    """Delete a user and everything stored for them (transactions, insights, category corrections, statement
    column mappings, savings goals, dismissed recurring payments) in one commit."""
    db.execute("DELETE FROM goals WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM recurring_dismissals WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM import_tokens WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM category_overrides WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM column_mappings WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM user_insights WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM transactions WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
