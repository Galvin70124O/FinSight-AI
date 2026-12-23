"""Take real screenshots of every page of FinSight, at desktop and phone width, in light and dark.

    python scripts/screenshots.py

Starts the app on a throwaway SQLite database with three made-up users, then saves
docs/screenshots/<page>-<width>-<theme>.png:

- "sample" has the bundled sample data, two goals and one dismissed payment
- "statement" has imported REVIEW_CSV, so two people's transfers still need a category
- "newcomer" has nothing yet

Needs the dev requirements (Playwright) and Google Chrome, or Playwright's Chromium.
Nothing from the run is kept: the database lives in a temporary folder.
"""
from __future__ import annotations

import os
import secrets
import sys
import tempfile
import threading
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
PORT = 5077
BASE = f"http://127.0.0.1:{PORT}"
PASSWORD = secrets.token_urlsafe(16)  # new on every run, for accounts that only exist during it
# Goals for the sample user: name, target, months from now.
GOALS = [("Emergency fund", "1,50,000", 8), ("Goa trip", "60,000", 4)]
ERROR_PATH = "/screenshot-error"  # added to the app by this script only, to show the error page
# A made-up statement from a bank with no preset: account details above the header, column names FinSight
# doesn't know, so the column screen asks which is which.
COLUMNS_CSV = """Statement of account
Account holder,Meera Krishnan
Account number,XXXXXXXX4821
Period,01/10/2026 to 31/10/2026

Posted on,Details,Ref no,Paid out,Paid in,Left in account
01/10/2026,ACH/SALARY/KAVERI SOFTLABS/OCT2026,ACH881920,,"85,000.00","1,32,410.50"
02/10/2026,IMPS/P2A/412345678901/KAVYA NAIR/rent oct,IMPS77120,"14,000.00",,"1,18,410.50"
03/10/2026,UPI/ZOMATO LTD/412345678902/Paid via PhonePe,UPI55102,486.00,,"1,17,924.50"
04/10/2026,UPI/SWIGGY INSTAMART/412345678905/Order,UPI55188,"1,240.00",,"1,16,684.50"
06/10/2026,BIL/BPAY/000123456/BESCOM,BIL20931,"1,890.00",,"1,14,794.50"
"""
# A made-up statement without categories: keyword rules, model guesses and merchants left for the user.
REVIEW_CSV = """Date,Amount,Type,Description
2026-10-01,85000,Income,ACH/SALARY/KAVERI SOFTLABS/OCT2026
2026-10-02,14000,Expense,IMPS/P2A/412345678901/KAVYA NAIR/ABCD0001234/rent oct
2026-10-03,486,Expense,UPI/ZOMATO LTD/412345678902/Paid via PhonePe
2026-10-09,312,Expense,UPI/ZOMATO LTD/412345678903/Paid via PhonePe
2026-10-17,655,Expense,UPI/ZOMATO LTD/412345678904/Paid via PhonePe
2026-10-04,1240,Expense,UPI/SWIGGY INSTAMART/412345678905/Order
2026-10-11,968,Expense,UPI/SWIGGY INSTAMART/412345678906/Order
2026-10-05,214,Expense,UPI/UBER INDIA/412345678907/Ride
2026-10-12,187,Expense,UPI/UBER INDIA/412345678908/Ride
2026-10-06,1890,Expense,BIL/BPAY/000123456/BESCOM
2026-10-07,399,Expense,UPI/JIO PREPAID/412345678909/Recharge
2026-10-08,649,Expense,NACH AUTO DEBIT/NETFLIX.COM/SI 7788
2026-10-10,90,Expense,UPI/SRI GANAPATHI TIFFIN ROOM/412345678910
2026-10-18,120,Expense,UPI/SRI GANAPATHI TIFFIN ROOM/412345678911
2026-10-13,740,Expense,POS 4591XXXXXX1234 NEW HEALTH MEDICALS PUNE
2026-10-14,2000,Expense,UPI/RAHUL S/412345678912
2026-10-15,450,Expense,UPI/ANITA K/412345678913/split dinner
2026-10-16,3000,Expense,ATM WDL/SBI ATM ANNA NAGAR/123456
"""
WIDTHS = {1440: 900, 390: 844}
THEMES = ("light", "dark")


def odd_month(page) -> None:
    """The month with the unusual payment, so the picture shows both kinds of mark."""
    page.goto(f"{BASE}/dashboard")
    page.locator(".need a").first.click()
    page.goto(page.url.split("#")[0])


def month_summary(page) -> None:
    odd_month(page)
    page.click("[data-month-more]")


def upload(text: str, name: str):
    """Choose a file and stop at the screen that follows; nothing is saved until its button is pressed."""
    def step(page) -> None:
        page.goto(f"{BASE}/upload")
        page.set_input_files("input[type=file]", {"name": name, "mimeType": "text/csv", "buffer": text.encode()})
        page.click("form.form button[type=submit]")
    return step


# Picture name: whose account (None: signed out), and the address or the steps that open it.
PAGES = {
    "landing": (None, "/"),
    "login": (None, "/login"),
    "register": (None, "/register"),
    "privacy": (None, "/privacy"),
    "terms": (None, "/terms"),
    "dashboard": ("sample", "/dashboard"),
    "transactions": ("sample", odd_month),
    "transactions-summary": ("sample", month_summary),  # phone only: on a desktop it is always open
    "goal": ("sample", "/goals/new"),
    "upload": ("sample", "/upload"),
    "import-columns": ("sample", upload(COLUMNS_CSV, "account-statement-october.csv")),
    "import-review": ("sample", upload(REVIEW_CSV, "statement-october.csv")),
    "error-404": ("sample", "/no-such-page"),
    "error-500": ("sample", ERROR_PATH),
    "categories": ("statement", "/categories"),
    "dashboard-empty": ("newcomer", "/dashboard"),
}


def sign_up(browser, name: str):
    """A new user, signed in; returns its page."""
    page = browser.new_context().new_page()
    page.goto(f"{BASE}/register")
    for field, value in (("username", name), ("email", f"{name}@example.com"), ("password", PASSWORD), ("confirm_password", PASSWORD)):
        page.fill(f"input[name={field}]", value)
    page.click("form.form button[type=submit]")
    page.wait_for_load_state("networkidle")
    if "/login" in page.url:
        page.fill("input[name=username]", name)
        page.fill("input[name=password]", PASSWORD)
        page.click("form.form button[type=submit]")
        page.wait_for_load_state("networkidle")
    return page


def fill_sample(page) -> None:
    """The sample data, two goals, and the last recurring payment dismissed so the fold shows."""
    page.goto(f"{BASE}/dashboard")
    page.click("#demoForm button")
    page.wait_for_load_state("networkidle")
    today = date.today()
    for name, target, months in GOALS:
        index = today.year * 12 + today.month - 1 + months
        page.goto(f"{BASE}/goals/new")
        page.fill("#goal-name", name)
        page.fill("#goal-target", target)
        page.fill("#goal-target_date", date(index // 12, index % 12 + 1, 1).isoformat())
        page.click("form.form button[type=submit]")
        page.wait_for_load_state("networkidle")
    mark = page.locator("#recurring .pen").last
    mark.locator("summary").click()
    mark.locator("button").click()
    page.wait_for_load_state("networkidle")


def save_statement(page) -> None:
    upload(REVIEW_CSV, "statement-october.csv")(page)
    page.click("form.review-form button[type=submit]")
    page.wait_for_load_state("networkidle")


def storages(browser) -> dict:
    """Sign the users up and fill their accounts; returns each one's cookies, and None for signed out."""
    states = {None: None}
    for name, fill in (("sample", fill_sample), ("statement", save_statement), ("newcomer", lambda page: None)):
        page = sign_up(browser, name)
        fill(page)
        page.goto(f"{BASE}/dashboard")  # shows, and so clears, the messages from the steps above
        states[name] = page.context.storage_state()
        page.context.close()
    return states


def take(browser, states: dict, width: int, theme: str) -> int:
    taken = 0
    for user, storage in states.items():
        # Reduced motion: the pen ring is drawn at once. bypass_csp: the <style> below, which the app's CSP refuses.
        context = browser.new_context(viewport={"width": width, "height": WIDTHS[width]}, storage_state=storage, reduced_motion="reduce",
                                      bypass_csp=True, has_touch=width < 700, is_mobile=width < 700)
        context.add_init_script(f"try {{ localStorage.setItem('finsight-theme', '{theme}'); }} catch (e) {{}}")
        page = context.new_page()
        for name, (owner, target) in PAGES.items():
            if owner != user or (name == "transactions-summary" and width > 700):
                continue
            if callable(target):
                target(page)
                page.wait_for_load_state("networkidle")
            else:
                page.goto(BASE + target)
            page.evaluate("document.fonts.ready")
            # A full-page picture would paint bars fixed to the screen mid-page; put them in the flow instead.
            if page.evaluate("document.documentElement.scrollHeight > innerHeight"):
                page.add_style_tag(content=".tabbar, .review-actions { position: static !important; } body.signed-in { padding-bottom: 0 !important; }")
            page.screenshot(path=SHOTS / f"{name}-{width}-{theme}.png", full_page=True)
            taken += 1
        context.close()
    return taken


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="finsight-shots-", ignore_cleanup_errors=True) as tmp:
        # The app builds itself on import, so point it at the throwaway database first, never at a real one.
        os.environ["DATABASE_PATH"], os.environ["DATABASE_URL"] = str(Path(tmp) / "shots.db"), ""
        sys.path.insert(0, str(ROOT))
        from werkzeug.serving import make_server
        from app import app

        def fail():
            raise RuntimeError("an unexpected error, for the error page screenshot")

        app.add_url_rule(ERROR_PATH, "screenshot_error", fail)
        server = make_server("127.0.0.1", PORT, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(channel="chrome")
                except Exception:  # no Google Chrome installed: Playwright's own Chromium (`playwright install chromium`)
                    browser = p.chromium.launch()
                states = storages(browser)
                taken = sum(take(browser, states, width, theme) for width in WIDTHS for theme in THEMES)
                browser.close()
        finally:
            server.shutdown()
    print(f"Saved {taken} pictures to {SHOTS}")


if __name__ == "__main__":
    main()
