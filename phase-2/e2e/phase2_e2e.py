"""Phase 2 E2E: real browser -> Next.js -> FastAPI -> Postgres/pgvector -> STUB Ollama server."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright, expect

WEB = "http://localhost:3000"
ok = True
def check(name, cond):
    global ok; print(("PASS " if cond else "FAIL ") + name); ok = ok and cond

def start_stub():
    p = subprocess.Popen([sys.executable, "/home/claude/study-agent/e2e/fake_ollama.py"]); time.sleep(1); return p

def register(page, email):
    page.goto(f"{WEB}/register")
    page.fill("input[autocomplete=name]", "E2E User"); page.fill("input[type=email]", email)
    page.fill("input[type=password]", "password123"); page.click("button[type=submit]")
    page.wait_for_url("**/dashboard")

def upload(page, path):
    page.set_input_files("[data-testid=file-input]", path)

stub = start_stub()
stamp = int(time.time())
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(); page = ctx.new_page()
        errors = []; page.on("pageerror", lambda e: errors.append(str(e)))
        register(page, f"p2a{stamp}@example.com")
        page.get_by_role("link", name="My Library").first.click(); page.wait_for_url("**/library")

        # subject
        page.fill("input[placeholder^='New subject']", "Operating Systems"); page.click("text=Add")
        page.wait_for_selector("button:has-text('Operating Systems')")
        check("subject created and selected", True)

        # PDF upload -> processing -> completed
        upload(page, "/tmp/e2e_files/os_notes.pdf")
        row = page.locator("[data-testid=doc-row]", has_text="os_notes.pdf")
        expect(row).to_be_visible(timeout=10000)
        expect(row.get_by_test_id("doc-status")).to_have_text("Completed", timeout=20000)
        check("PDF uploads and reaches Completed", True)
        check("PDF page count shown", "2 pages" in row.inner_text())

        # DOCX upload
        upload(page, "/tmp/e2e_files/networks.docx")
        expect(page.locator("[data-testid=doc-row]", has_text="networks.docx").get_by_test_id("doc-status")).to_have_text("Completed", timeout=20000)
        check("DOCX uploads and reaches Completed", True)

        # duplicate + wrong type are rejected with clear messages
        upload(page, "/tmp/e2e_files/os_notes.pdf")
        expect(page.locator("[role=alert]", has_text="already uploaded")).to_be_visible(timeout=10000)
        check("duplicate upload rejected with message", True)
        upload(page, "/tmp/e2e_files/notes.txt")
        expect(page.locator("[role=alert]", has_text="Only PDF and DOCX")).to_be_visible(timeout=10000)
        check("unsupported file type rejected with message", True)

        # search shows cited source + page
        page.fill("input[placeholder^='Ask about']", "what conditions cause a deadlock"); page.click("button:has-text('Search')")
        res = page.get_by_test_id("search-results")
        expect(res).to_be_visible(timeout=10000)
        first = res.locator("li").first.inner_text()
        check("search top result cites os_notes.pdf page 2", "os_notes.pdf" in first and "page 2" in first and "circular wait" in first)

        # failure + retry: take the embedding service down, upload, then bring it back
        stub.terminate(); stub.wait()
        page.fill("input[placeholder^='New subject']", "Databases"); page.click("text=Add")
        page.wait_for_selector("button:has-text('Databases')")
        upload(page, "/tmp/e2e_files/db_notes.pdf")
        drow = page.locator("[data-testid=doc-row]", has_text="db_notes.pdf")
        expect(drow.get_by_test_id("doc-status")).to_have_text("Failed", timeout=40000)
        check("embedding outage marks document Failed with readable error", "Ollama" in drow.inner_text())
        stub = start_stub()
        drow.get_by_text("Retry").click()
        expect(drow.get_by_test_id("doc-status")).to_have_text("Completed", timeout=20000)
        check("Retry after outage reaches Completed", True)

        # subject filter
        page.click("button:has-text('All documents')")
        expect(page.locator("[data-testid=doc-row]")).to_have_count(3, timeout=10000)
        page.click("button:has-text('Databases')")
        expect(page.locator("[data-testid=doc-row]")).to_have_count(1, timeout=10000)
        check("subject filter works", True)

        # delete
        page.click("button:has-text('All documents')")
        page.once("dialog", lambda d: d.accept())
        page.locator("[data-testid=doc-row]", has_text="networks.docx").get_by_text("Delete").click()
        expect(page.locator("[data-testid=doc-row]")).to_have_count(2, timeout=10000)
        check("delete removes the document", True)

        # a second user sees none of this and finds nothing
        ctx2 = b.new_context(); page2 = ctx2.new_page()
        register(page2, f"p2b{stamp}@example.com")
        page2.get_by_role("link", name="My Library").first.click(); page2.wait_for_url("**/library")
        expect(page2.get_by_text("No documents here yet")).to_be_visible(timeout=10000)
        page2.fill("input[placeholder^='Ask about']", "deadlock circular wait round robin"); page2.click("button:has-text('Search')")
        expect(page2.get_by_text("No matching passages")).to_be_visible(timeout=10000)
        check("second user sees no documents and search finds nothing", True)

        check("no uncaught page errors", not errors)
        b.close()
finally:
    stub.terminate()
print("\nRESULT:", "ALL PASSED" if ok else "FAILURES"); sys.exit(0 if ok else 1)
