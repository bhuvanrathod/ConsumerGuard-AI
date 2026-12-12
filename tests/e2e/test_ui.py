"""
Browser tests of the whole application (Microsoft Edge via Playwright).

They start the real backend (Gemini replaced, throwaway data) and the Streamlit
interface on free ports. Skipped unless requested:

  set CONSUMERGUARD_E2E=1          (PowerShell: $env:CONSUMERGUARD_E2E = "1")
  python -m pytest tests/e2e

CONSUMERGUARD_SHOTS=<folder> also saves screenshots.
"""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

if os.environ.get("CONSUMERGUARD_E2E") != "1":
    pytest.skip("set CONSUMERGUARD_E2E=1 to run browser tests", allow_module_level=True)

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect

ROOT = Path(__file__).resolve().parents[2]
PHONE = ("I purchased a smartphone online for ₹25,000. After 10 days, it stopped working. "
         "The seller refuses to replace or repair it. What are my rights?")
SOFA = "I ordered a sofa for ₹18,000 and it has not been delivered after two months."
WAIT = 60_000
_SERVERS: dict = {}
expect.set_options(timeout=WAIT)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for(url: str, process) -> None:
    for _ in range(180):
        if process.poll() is not None:
            raise RuntimeError(f"server for {url} exited")
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"{url} not ready")


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    work = tmp_path_factory.mktemp("e2e")
    api_port, ui_port = _free_port(), _free_port()
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "CONSUMEGUARD_API_URL": f"http://127.0.0.1:{api_port}"}
    log = open(work / "servers.log", "w", encoding="utf-8")
    processes = []
    try:
        api = subprocess.Popen(
            [sys.executable, "tests/e2e/fake_backend.py", str(work / "data"), str(api_port)],
            cwd=ROOT, env=env, stdout=log, stderr=log)
        processes.append(api)
        _wait_for(f"http://127.0.0.1:{api_port}/api/health", api)
        ui = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "frontend/streamlit_app.py",
             "--server.port", str(ui_port), "--server.headless", "true"],
            cwd=ROOT, env=env, stdout=log, stderr=log)
        processes.append(ui)
        url = f"http://localhost:{ui_port}"
        _wait_for(url + "/_stcore/health", ui)
        _SERVERS["api"] = api
        yield url
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            process.wait(timeout=15)
        log.close()


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as playwright:
        instance = playwright.chromium.launch(channel="msedge")
        yield instance
        instance.close()


class App:
    """Small helper around a browser page showing the interface."""

    def __init__(self, page, base):
        self.page, self.base, self.errors = page, base, []
        page.on("pageerror", lambda error: self.errors.append(str(error)))

    def settle(self):
        page = self.page
        page.wait_for_timeout(400)
        page.locator('[data-testid="stMainBlockContainer"]').wait_for(timeout=WAIT)
        page.wait_for_function(
            """() => {
                const app = document.querySelector('[data-testid="stApp"]');
                return app && app.getAttribute('data-test-script-state') !== 'running'
                  && !document.querySelector('[data-testid="stSkeleton"]');
            }""", timeout=WAIT)
        page.wait_for_timeout(700)
        assert page.locator('[data-testid="stException"]').count() == 0, \
            page.locator('[data-testid="stException"]').first.inner_text()

    def go(self, path=""):
        self.page.goto(f"{self.base}/{path}")
        # The sidebar's last feature link shows the first script run has reached it.
        self.page.get_by_role("button", name="About ConsumerGuard").first.wait_for(
            state="attached", timeout=WAIT)
        self.settle()

    @property
    def main(self):
        return self.page.locator('[data-testid="stMain"]')

    @property
    def sidebar(self):
        return self.page.locator('[data-testid="stSidebar"]')

    def click(self, name, scope=None, exact=True):
        (scope or self.page).get_by_role("button", name=name, exact=exact).first.click()
        self.settle()

    def shot(self, name, full=False):
        folder = os.environ.get("CONSUMERGUARD_SHOTS")
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(Path(folder) / f"{name}.png"), full_page=full)

    def register(self, name, email, password="secret123"):
        self.go("signin")
        self.page.get_by_role("tab", name="Create account").click()
        panel = self.page.get_by_role("tabpanel", name="Create account")
        panel.get_by_label("Name", exact=True).fill(name)
        panel.get_by_label("Email").fill(email)
        panel.get_by_label("Password", exact=True).fill(password)
        panel.get_by_label("Confirm password").fill(password)
        panel.get_by_role("button", name="Create account").click()

    def login(self, email, password="secret123"):
        self.go("signin")
        panel = self.page.get_by_role("tabpanel", name="Sign in")
        panel.get_by_label("Email").fill(email)
        panel.get_by_label("Password", exact=True).fill(password)
        panel.get_by_role("button", name="Sign in").click()

    def submit_complaint(self, text):
        box = self.page.get_by_label("Your complaint")
        box.fill(text)
        box.press("Tab")
        self.settle()
        self.page.get_by_role("button", name="Analyse complaint").click()

    def ask(self, question):
        box = self.page.get_by_placeholder("Ask a follow-up question about this complaint")
        box.fill(question)
        box.press("Enter")

    def history_titles(self):
        # Streamlit keeps a hidden twin of buttons that have tooltips.
        rows = self.sidebar.locator('[class*="st-key-cg_open_"] button:visible')
        return [t.strip() for t in rows.all_inner_texts()]

    def row_menu(self, title_start, action):
        row = self.sidebar.locator('[class*="st-key-cg_row_"]').filter(has_text=title_start)
        row.locator('[data-testid="stPopover"] button:visible').click()
        self.page.get_by_test_id("stPopoverBody").get_by_role("button", name=action).click()
        self.page.get_by_role("dialog").wait_for()


@pytest.fixture(scope="module")
def app(browser, base_url):
    context = browser.new_context(viewport={"width": 1366, "height": 860})
    yield App(context.new_page(), base_url)
    context.close()


# The tests below run in order and share one signed-in browser.

def test_public_pages_and_navigation(app):
    app.go()
    expect(app.main).to_contain_text("Understand your rights")
    app.shot("home", full=True)
    for label, heading in (
        ("Consumer Rights & Legal Sources", "Consumer rights and legal sources"),
        ("Complaint Guidance", "Complaint guidance"),
        ("About ConsumerGuard", "About ConsumerGuard AI"),
        ("Home", "Understand your rights"),
    ):
        app.click(label, app.sidebar)
        expect(app.main.locator("h1")).to_contain_text(heading)
        app.shot(heading.split()[0].lower() + "_page")


def test_source_catalogue_and_filter(app):
    app.go("sources")
    app.page.get_by_role("tab", name="Document catalogue").click()
    expect(app.main).to_contain_text("Consumer Protection Act, 2019")
    box = app.page.get_by_placeholder("Filter by title, authority or file name")
    box.fill("e-commerce")
    box.press("Enter")
    app.settle()
    expect(app.main).to_contain_text("1 document")
    app.shot("sources_filtered")


def test_footer_links_work(app):
    app.go("about")
    footer = app.page.locator(".st-key-cg_footer")
    helpline = footer.get_by_role("link", name="National Consumer Helpline")
    assert helpline.get_attribute("href") == "https://consumerhelpline.gov.in"
    footer.get_by_role("link", name="Complaint guidance").click()
    app.settle()
    expect(app.main.locator("h1")).to_contain_text("Complaint guidance")


@pytest.mark.parametrize("path", ["assistant", "account", "admin"])
def test_protected_pages_require_sign_in(app, path):
    app.go(path)
    expect(app.main).to_contain_text("Sign in required")


def test_registration_and_login_errors(app):
    app.login("nobody@example.com", "wrong-password")
    expect(app.main).to_contain_text("Invalid email or password")
    app.shot("signin_error")
    app.register("Asha Rao", "asha@example.com", "123")
    expect(app.main).to_contain_text("at least 6 characters")


def test_register_signs_in(app):
    app.register("Asha Rao", "asha@example.com")
    app.page.wait_for_url("**/assistant**")
    app.settle()
    expect(app.sidebar).to_contain_text("asha@example.com")
    expect(app.sidebar).to_contain_text("Your conversations will appear here")
    app.shot("new_conversation")


def test_empty_complaint_message(app):
    app.click("Analyse complaint")
    expect(app.main).to_contain_text("Please describe your complaint")


def test_example_button_fills_the_box(app):
    app.click("Delayed delivery")
    expect(app.page.get_by_label("Your complaint")).to_have_value(re.compile("furniture"))


def test_draft_survives_page_navigation(app):
    box = app.page.get_by_label("Your complaint")
    box.fill("An unsent draft complaint about a kettle")
    box.press("Tab")
    app.settle()
    app.click("About ConsumerGuard", app.sidebar)
    app.click("AI Complaint Assistant", app.sidebar)
    expect(app.page.get_by_label("Your complaint")).to_have_value("An unsent draft complaint about a kettle")


def test_submit_complaint_shows_loading_then_analysis(app):
    app.submit_complaint(PHONE)
    expect(app.main).to_contain_text("Searching the legal knowledge base")
    # No second submit button is left on screen while the request runs.
    expect(app.page.get_by_role("button", name="Analyse complaint")).to_have_count(0)
    app.shot("loading")
    expect(app.main).to_contain_text("Suggested follow-up questions")
    app.settle()
    for heading in ("Complaint category", "Applicable consumer rights", "Possible violations",
                    "Where to file a complaint"):
        expect(app.main).to_contain_text(heading)
    expect(app.main).to_contain_text("Could not match these references")
    assert re.search(r"/assistant\?c=\d+", app.page.url)
    assert len(app.history_titles()) == 1
    expect(app.sidebar).to_contain_text("Today", ignore_case=True)
    app.shot("analysis", full=True)


def test_sources_expand_with_page_numbers(app):
    app.main.get_by_text(re.compile(r"^Sources: ")).click()
    expect(app.main).to_contain_text("Retrieved legal evidence")
    expect(app.main).to_contain_text(re.compile(r"Source 1 · PDF page \d+"))
    app.page.locator(".cg-passage").first.scroll_into_view_if_needed()
    app.shot("sources_open")


def test_complaint_draft_is_editable_and_downloadable(app):
    app.main.get_by_text("Open the editable draft").click()
    expect(app.page.get_by_label("Complaint draft")).to_have_value(re.compile("Seller name"))
    with app.page.expect_download() as download:
        app.page.get_by_role("button", name="Download as text file").click()
    assert download.value.suggested_filename == "consumer-complaint-draft.txt"


def test_followup_by_suggestion_and_by_typing(app):
    app.click("Can I request a refund?")
    expect(app.main).to_contain_text("Stand-in reply to: Can I request a refund?")
    app.settle()
    app.ask("What proof do I need?")
    expect(app.main).to_contain_text("Stand-in reply to: What proof do I need?")
    app.settle()
    assert app.page.locator('[class*="st-key-cg_msg_user_"]').count() == 3
    app.shot("followups")


def test_refresh_restores_the_conversation(app):
    app.page.reload()
    app.settle()
    expect(app.sidebar).to_contain_text("asha@example.com")
    expect(app.main).to_contain_text("Stand-in reply to: What proof do I need?")
    assert app.page.locator('[class*="st-key-cg_msg_user_"]').count() == 3


def test_open_conversation_survives_refresh_on_another_page(app):
    app.click("Complaint Guidance", app.sidebar)
    app.page.reload()
    app.settle()
    app.click("AI Complaint Assistant", app.sidebar)
    expect(app.main).to_contain_text("What proof do I need?")


def test_new_conversation_keeps_old_ones_and_creates_nothing_yet(app):
    app.click("New conversation", app.sidebar)
    expect(app.main.locator("h1")).to_contain_text("Describe your complaint")
    expect(app.page.get_by_label("Your complaint")).to_have_value("")
    assert "?c=" not in app.page.url
    assert len(app.history_titles()) == 1


def test_quota_error_then_retry(app):
    app.submit_complaint(SOFA + " SIMULATE-QUOTA")
    expect(app.main).to_contain_text("quota has been reached")
    app.settle()
    assert len(app.history_titles()) == 2
    app.shot("quota_error")
    app.click("Generate response")
    expect(app.main).to_contain_text("Suggested follow-up questions")
    app.settle()
    assert len(app.history_titles()) == 2
    assert app.page.locator('[class*="st-key-cg_msg_user_"]').count() == 1


def test_newest_conversation_first_and_reopen_old_one(app):
    titles = app.history_titles()
    assert titles[0].startswith("Sofa") and titles[1].startswith("Smartphone")
    app.sidebar.get_by_role("button", name=re.compile("^Smartphone")).click()
    app.settle()
    expect(app.main).to_contain_text("Stand-in reply to: What proof do I need?")
    expect(app.sidebar.locator('[class*="__active"]').filter(has_text="Smartphone")).to_have_count(1)


def test_search(app):
    box = app.page.get_by_placeholder("Search conversations")
    box.fill("sofa")
    box.press("Enter")
    app.settle()
    assert [t[:4] for t in app.history_titles()] == ["Sofa"]
    app.shot("search")
    box.fill("zzzz")
    box.press("Enter")
    app.settle()
    expect(app.sidebar).to_contain_text("No conversations match")
    box.fill("")
    box.press("Enter")
    app.settle()
    assert len(app.history_titles()) == 2


def test_rename(app):
    app.row_menu("Smartphone", "Rename")
    dialog = app.page.get_by_role("dialog")
    dialog.get_by_label("Title").fill("Phone warranty claim")
    dialog.get_by_role("button", name="Save title").click()
    expect(app.sidebar).to_contain_text("Phone warranty claim")
    app.settle()


def test_delete_asks_for_confirmation(app):
    app.row_menu("Sofa", "Delete")
    expect(app.page.get_by_test_id("stPopoverBody")).to_be_hidden()
    app.shot("delete_confirm")
    app.page.get_by_role("dialog").get_by_role("button", name="Cancel").click()
    app.settle()
    assert len(app.history_titles()) == 2
    app.row_menu("Sofa", "Delete")
    app.page.get_by_role("dialog").get_by_role("button", name="Delete conversation").click()
    expect(app.sidebar.locator('[class*="st-key-cg_open_"] button:visible')).to_have_count(1)
    app.settle()
    assert app.history_titles() == ["Phone warranty claim"]


def test_sidebar_collapses_and_reopens(app):
    app.sidebar.hover()
    app.page.get_by_test_id("stSidebarCollapseButton").locator("button").click()
    expect(app.sidebar).to_have_attribute("data-collapsed", "true")
    app.shot("sidebar_collapsed")
    app.page.get_by_test_id("stExpandSidebarButton").click()
    expect(app.sidebar).to_have_attribute("data-collapsed", "false")


def _wait_background(page, colour: str) -> None:
    """Streamlit applies the saved theme shortly after a page load."""
    page.wait_for_function(
        """colour => getComputedStyle(
            document.querySelector('[data-testid="stApp"]')).backgroundColor === colour""",
        arg=colour, timeout=WAIT)


DARK, LIGHT = "rgb(11, 19, 38)", "rgb(255, 255, 255)"


def test_theme_switch_persists_and_keeps_session(app):
    app.go("assistant")
    app.click("Dark theme", app.sidebar)
    _wait_background(app.page, DARK)
    app.settle()
    expect(app.sidebar).to_contain_text("asha@example.com")
    app.sidebar.get_by_role("button", name="Phone warranty claim").click()
    app.settle()
    app.shot("dark_conversation")
    for path in ("sources", "guidance", "account"):
        app.go(path)
        _wait_background(app.page, DARK)
        app.page.wait_for_timeout(500)
        app.shot(f"dark_{path}")
    app.click("Light theme", app.sidebar)
    _wait_background(app.page, LIGHT)
    app.settle()
    app.shot("account_light")


def test_logout_then_login_restores_history(app):
    app.go("assistant")
    app.click("Log out", app.sidebar)
    expect(app.main).to_contain_text("You have been signed out")
    expect(app.sidebar).not_to_contain_text("Phone warranty claim")
    app.page.reload()
    app.settle()
    expect(app.sidebar).not_to_contain_text("asha@example.com")
    app.login("asha@example.com")
    app.page.wait_for_url("**/assistant**")
    app.settle()
    assert app.history_titles() == ["Phone warranty claim"]


def test_second_user_sees_nothing_of_the_first(app, browser, base_url):
    context = browser.new_context(viewport={"width": 1366, "height": 860})
    other = App(context.new_page(), base_url)
    other.register("Ravi", "ravi@example.com")
    other.page.wait_for_url("**/assistant**")
    other.settle()
    assert other.history_titles() == []
    other.go("assistant?c=1")  # the first user's conversation id
    expect(other.main).not_to_contain_text("smartphone online for")
    assert other.history_titles() == []
    other.go("admin")
    expect(other.main).to_contain_text("Administrator access required")
    context.close()


def test_server_session_expiry_signs_out(app, browser, base_url):
    context = browser.new_context()
    context.add_cookies([{"name": "cg_session", "value": "a.b.c", "url": base_url}])
    visitor = App(context.new_page(), base_url)
    visitor.go("assistant")
    expect(visitor.main).to_contain_text("Sign in required")
    context.close()


def test_admin_dashboard(app, browser, base_url, tmp_path):
    context = browser.new_context(viewport={"width": 1366, "height": 860})
    admin = App(context.new_page(), base_url)
    admin.login("admin@example.com", "admin-pass-123")
    admin.page.wait_for_url("**/assistant**")
    admin.settle()
    admin.click("Admin dashboard", admin.sidebar)
    expect(admin.main).to_contain_text("Indexed passages")
    admin.shot("admin_overview")

    tab = lambda name: admin.page.get_by_role("tab", name=name).click()
    tab("Documents")
    expect(admin.main.locator('[data-testid="stDataFrame"]').first).to_be_visible()
    admin.shot("admin_documents")

    tab("Upload")
    circular = tmp_path / "zebra_circular.txt"
    circular.write_text("A zebra voucher holder is entitled to a refund within seven days.", encoding="utf-8")
    admin.page.locator('input[type="file"]').set_input_files(str(circular))
    admin.settle()
    admin.page.get_by_label("Document title").fill("Zebra Circular")
    admin.click("Upload and index")
    expect(admin.main).to_contain_text("Indexed zebra_circular.txt")

    tab("Retrieval diagnostics")
    admin.page.get_by_label("Query").fill("zebra voucher refund")
    admin.click("Run retrieval")
    expect(admin.main).to_contain_text("zebra_circular.txt")
    admin.shot("admin_diagnostics")

    tab("Documents")
    admin.page.get_by_test_id("stSelectbox").locator("input").click()
    admin.page.get_by_test_id("stSelectbox").locator("input").fill("Zebra")
    admin.page.keyboard.press("Enter")
    admin.settle()
    admin.click("Remove selected document")
    admin.page.get_by_role("dialog").get_by_role("button", name="Remove document").click()
    expect(admin.main).to_contain_text("Removed zebra_circular.txt")
    admin.settle()

    tab("Maintenance")
    expect(admin.page.get_by_role("button", name="Re-ingest documents")).to_be_disabled()
    admin.shot("admin_maintenance")
    tab("Users")
    expect(admin.main.locator('[data-testid="stDataFrame"]').last).to_be_visible()
    assert admin.history_titles() == []  # no access to other people's conversations
    assert not admin.errors
    context.close()


@pytest.mark.parametrize("width,height,label", [(390, 844, "phone"), (820, 1180, "tablet")])
def test_small_screens(browser, base_url, width, height, label):
    context = browser.new_context(viewport={"width": width, "height": height}, has_touch=True)
    small = App(context.new_page(), base_url)
    small.login("asha@example.com")
    small.page.wait_for_url("**/assistant**")
    small.settle()
    if small.sidebar.get_attribute("data-collapsed") != "false":
        small.page.get_by_test_id("stExpandSidebarButton").click()
    expect(small.sidebar).to_have_attribute("data-collapsed", "false")
    small.page.wait_for_timeout(800)
    small.shot(f"{label}_drawer")
    # The title and its menu stay on one line.
    row = small.sidebar.locator('[class*="st-key-cg_row_"]').first
    title = row.locator('[class*="st-key-cg_open_"] button:visible').bounding_box()
    menu = row.locator('[data-testid="stPopover"] button:visible').bounding_box()
    assert abs((title["y"] + title["height"] / 2) - (menu["y"] + menu["height"] / 2)) < 12
    small.sidebar.get_by_role("button", name="Phone warranty claim").click()
    small.settle()
    if label == "phone" and small.sidebar.get_attribute("data-collapsed") == "false":
        small.page.get_by_test_id("stSidebarCollapseButton").locator("button").click()
        small.settle()
    expect(small.main).to_contain_text("Complaint category")
    small.shot(f"{label}_conversation")
    for path in ("", "assistant", "sources", "guidance", "about"):
        small.go(path)
        overflow = small.page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 1, f"{label} /{path} scrolls sideways by {overflow}px"
    small.shot(f"{label}_about")
    assert not small.errors
    context.close()


def test_no_browser_errors(app):
    assert app.errors == []


def test_backend_outage_shows_a_message(app):
    """Runs last: it stops the backend."""
    app.go("assistant")
    expect(app.sidebar).to_contain_text("asha@example.com")
    _SERVERS["api"].terminate()
    _SERVERS["api"].wait(timeout=15)
    app.click("New conversation", app.sidebar)
    expect(app.sidebar).to_contain_text("Cannot reach the ConsumerGuard server")
    app.submit_complaint("The kettle I bought stopped working after one day.")
    expect(app.main).to_contain_text("Cannot reach the ConsumerGuard server")
    app.settle()
    expect(app.page.get_by_label("Your complaint")).to_have_value(re.compile("kettle"))
    app.shot("backend_offline")
