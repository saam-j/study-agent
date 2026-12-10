"""Phase 1 end-to-end test: real browser -> real Next.js -> real FastAPI -> real Postgres."""
import sys, time
from playwright.sync_api import sync_playwright, expect

WEB = "http://localhost:3000"
email = f"e2e{int(time.time())}@example.com"
ok = True

def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok = ok and cond

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    # unauthenticated access to protected page redirects to login
    page.goto(f"{WEB}/dashboard")
    page.wait_for_url("**/login")
    check("unauthenticated /dashboard redirects to /login", True)

    # register
    page.goto(f"{WEB}/register")
    page.fill("input[autocomplete=name]", "E2E Tester")
    page.fill("input[type=email]", email)
    page.fill("input[type=password]", "password123")
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard")
    check("register lands on dashboard", "Hi, E2E" in page.inner_text("h1"))
    expect(page.get_by_test_id("system-status")).to_contain_text("pgvector ready", timeout=10000)
    check("dashboard shows backend + db + pgvector connected", True)

    # sidebar navigation
    for label, path in [("My Library","/library"),("AI Tutor","/tutor"),("Exam Preparation","/exam-prep"),("Focus Mode","/focus"),("Progress","/progress"),("Dashboard","/dashboard")]:
        page.get_by_role("link", name=label).first.click()
        page.wait_for_url(f"**{path}")
    check("all 6 sidebar links navigate", True)

    # session persists across reload, then logout
    page.reload()
    page.wait_for_selector("text=Log out")
    check("session persists after reload", True)
    page.click("text=Log out")
    page.wait_for_url("**/login")
    check("logout redirects to login", True)

    # wrong password shows error
    page.fill("input[type=email]", email)
    page.fill("input[type=password]", "wrongpassword")
    page.click("button[type=submit]")
    page.wait_for_selector("form [role=alert]")
    check("wrong password shows error", "Incorrect" in page.inner_text("form [role=alert]"))

    # correct login
    page.fill("input[type=password]", "password123")
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard")
    check("login works", True)

    # mobile layout: sidebar hidden, menu button opens it
    page.set_viewport_size({"width": 390, "height": 800})
    page.reload()
    page.wait_for_selector("[aria-label='Open menu']")
    page.click("[aria-label='Open menu']")
    page.get_by_role("link", name="AI Tutor").first.click()
    page.wait_for_url("**/tutor")
    check("mobile menu opens and navigates", True)

    check("no uncaught page errors", not errors)
    b.close()

print("\nRESULT:", "ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
