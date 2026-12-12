"""
Browser tests of the website (Microsoft Edge via Playwright).

The real server runs on a free port with throwaway data and a stand-in for
Gemini. Skipped unless requested:

  set CONSUMERGUARD_E2E=1          (PowerShell: $env:CONSUMERGUARD_E2E = "1")
  python -m pytest tests/e2e/test_web.py

CONSUMERGUARD_SHOTS=<folder> also saves screenshots.

The tests run in order and share one browser tab for the main user.
"""

import io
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
DARK, LIGHT = "rgb(10, 17, 34)", "rgb(255, 255, 255)"
PUBLIC = ["/", "/sources", "/guidance", "/about", "/login", "/signup"]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⬀-⯿]")
WAIT = 45_000
expect.set_options(timeout=WAIT)
_SERVER: dict = {}
_PROBLEMS: list = []  # script errors and security-policy violations from every page


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    work = tmp_path_factory.mktemp("web")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    log = open(work / "server.log", "w", encoding="utf-8")
    server = subprocess.Popen(
        [sys.executable, "tests/e2e/fake_backend.py", str(work / "data"), str(port)],
        cwd=ROOT, stdout=log, stderr=log, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    try:
        for _ in range(180):
            if server.poll() is not None:
                raise RuntimeError("server exited")
            try:
                urllib.request.urlopen(url + "/api/health", timeout=2)
                break
            except OSError:
                time.sleep(1)
        _SERVER["process"] = server
        yield url
    finally:
        server.terminate()
        server.wait(timeout=15)
        log.close()


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as playwright:
        instance = playwright.chromium.launch(channel="msedge")
        yield instance
        instance.close()


def watch(page):
    page.on("pageerror", lambda error: _PROBLEMS.append(f"script: {error}"))
    page.on("console", lambda m: "Content Security Policy" in m.text and _PROBLEMS.append(m.text))
    page.on("dialog", lambda d: (_PROBLEMS.append(f"browser popup: {d.message}"), d.dismiss()))


class Site:
    def __init__(self, page, base):
        self.page, self.base = page, base
        watch(page)

    def go(self, path="/"):
        self.page.goto(self.base + path)
        # The header is drawn at once; the view appears when the session is known.
        self.page.locator("#main .view").wait_for()

    @property
    def path(self):
        return self.page.url.replace(self.base, "")

    @property
    def main(self):
        return self.page.locator("#main")

    @property
    def header(self):
        return self.page.locator("#site-header")

    @property
    def history(self):
        return self.page.locator(".history")

    def titles(self):
        return [t.strip() for t in self.page.locator(".history-item a").all_inner_texts()]

    def button(self, name, scope=None):
        return (scope or self.page).get_by_role("button", name=name, exact=True)

    def nav(self, name):
        self.page.locator("#main-nav").get_by_role("link", name=name, exact=True).click()

    def shot(self, name, full=False):
        folder = os.environ.get("CONSUMERGUARD_SHOTS")
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            self.page.wait_for_timeout(400)
            self.page.screenshot(path=str(Path(folder) / f"{name}.png"), full_page=full)

    def sign_up(self, name, email, password="secret123"):
        self.go("/signup")
        self.page.get_by_label("Full name").fill(name)
        self.page.get_by_label("Email address").fill(email)
        self.page.get_by_label("Password", exact=True).fill(password)
        self.page.get_by_label("Confirm password", exact=True).fill(password)
        self.button("Create account").click()

    def log_in(self, email, password="secret123", path="/login", button="Log in",
               email_label="Email address"):
        self.go(path)
        self.page.get_by_label(email_label).fill(email)
        self.page.get_by_label("Password", exact=True).fill(password)
        self.button(button, self.main).click()

    def admin_log_in(self, email, password):
        self.log_in(email, password, "/admin/login", "Log in to dashboard", "Administrator email")

    def log_out(self):
        self.page.locator(".account-button").click()
        self.button("Log out", self.header).click()
        expect(self.header.get_by_role("link", name="Sign up")).to_be_visible()

    def submit(self, text):
        self.page.get_by_label("Your complaint").fill(text)
        self.button("Analyse complaint").click()

    def answered(self):
        expect(self.page.get_by_label("Follow-up question")).to_be_enabled()

    def row_action(self, title_start, action):
        item = self.page.locator(".history-item").filter(has_text=title_start)
        item.locator(".row-button").click()
        item.locator(".row-menu").get_by_role("button", name=action).click()
        expect(self.page.get_by_role("dialog")).to_be_visible()

    def overflow(self):
        return self.page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")

    def background(self):
        return self.page.evaluate("() => getComputedStyle(document.body).backgroundColor")


def new_site(browser, base, **options):
    options.setdefault("viewport", {"width": 1366, "height": 860})
    context = browser.new_context(accept_downloads=True, **options)
    return context, Site(context.new_page(), base)


@pytest.fixture(scope="module")
def site(browser, base):
    context, instance = new_site(browser, base)
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    yield instance
    context.close()


# --- header, navigation, footer, theme ----------------------------------------

@pytest.mark.parametrize("path", PUBLIC)
def test_every_page_has_header_nav_and_footer(site, path):
    site.go(path)
    expect(site.header.get_by_role("link", name="ConsumerGuard AI")).to_be_visible()
    for label in ("Home", "AI Assistant", "Legal Sources", "Complaint Guidance", "About"):
        expect(site.page.locator("#main-nav").get_by_role("link", name=label, exact=True)).to_be_visible()
    expect(site.header.get_by_role("switch", name="Dark theme")).to_be_visible()
    footer = site.page.locator("#site-footer")
    for text in ("Explore", "Account", "Official help", "not a substitute"):
        expect(footer).to_contain_text(text, ignore_case=True)
    expect(site.main.locator("h1")).to_have_count(1)
    assert not EMOJI.search(site.page.locator("body").inner_text())
    assert site.overflow() <= 1


def test_admin_login_page_frame(site):
    site.go("/admin/login")
    expect(site.main.locator("h1")).to_have_text("Administrator login")
    expect(site.page.get_by_role("link", name="Back to website")).to_be_visible()
    expect(site.page.get_by_role("switch", name="Dark theme")).to_be_visible()
    site.shot("admin_login_page")


def test_home_page_sections(browser, base):
    context, visitor = new_site(browser, base)
    visitor.go("/")
    for heading in ("Start with your problem", "What do you need help with?", "How it works",
                    "Your six consumer rights", "Frequently asked questions", "Need help right now?"):
        expect(visitor.main.get_by_role("heading", name=heading)).to_be_visible()
    expect(visitor.main.get_by_text("legal documents searched")).to_have_count(0)
    expect(visitor.main.locator(".figures")).to_have_count(0)
    expect(visitor.main.locator(".topic")).to_have_count(6)
    question = visitor.main.get_by_text("Is this legal advice?")
    question.click()
    expect(visitor.main).to_contain_text("ConsumerGuard AI gives educational information")
    assert not EMOJI.search(visitor.page.locator("body").inner_text())
    visitor.shot("home", full=True)
    context.close()


def test_home_quick_start_keeps_the_text_through_sign_up(browser, base):
    context, visitor = new_site(browser, base)
    visitor.go("/")
    visitor.page.get_by_label("What happened?").fill("My new geyser leaks and the dealer will not take it back.")
    visitor.button("Get started").click()
    expect(visitor.page).to_have_url(base + "/signup")
    visitor.page.get_by_label("Full name").fill("Farah")
    visitor.page.get_by_label("Email address").fill("farah@example.com")
    visitor.page.get_by_label("Password", exact=True).fill("secret123")
    visitor.page.get_by_label("Confirm password", exact=True).fill("secret123")
    visitor.button("Create account").click()
    expect(visitor.page).to_have_url(base + "/assistant")
    expect(visitor.page.get_by_label("Your complaint")).to_have_value(re.compile("geyser leaks"))
    expect(visitor.history).to_contain_text("Your conversations will appear here")  # nothing sent yet
    visitor.go("/")
    visitor.main.locator(".topic").filter(has_text="Refund refused").click()
    expect(visitor.page.get_by_label("Your complaint")).to_have_value(re.compile("pair of shoes"))
    context.close()


def test_navigation_marks_current_page_and_supports_back(site):
    site.go("/")
    site.page.evaluate("() => { window.stayedLoaded = true; }")
    for label, path, heading in (
        ("Legal Sources", "/sources", "Consumer rights and legal sources"),
        ("Complaint Guidance", "/guidance", "How to take up a consumer complaint"),
        ("About", "/about", "About ConsumerGuard AI"),
    ):
        site.nav(label)
        expect(site.main.locator("h1")).to_have_text(heading)
        assert site.path == path
        expect(site.page.locator('#main-nav [aria-current="page"]')).to_have_text(label)
        expect(site.page).to_have_title(re.compile("ConsumerGuard AI"))
    site.page.go_back()
    expect(site.main.locator("h1")).to_have_text("How to take up a consumer complaint")
    site.page.go_forward()
    expect(site.main.locator("h1")).to_have_text("About ConsumerGuard AI")
    assert site.page.evaluate("() => window.stayedLoaded") is True
    site.shot("about")


def test_footer_links(site):
    site.go("/about")
    footer = site.page.locator("#site-footer")
    helpline = footer.get_by_role("link", name="National Consumer Helpline")
    assert helpline.get_attribute("href") == "https://consumerhelpline.gov.in"
    assert helpline.get_attribute("target") == "_blank"
    footer.get_by_role("link", name="Admin login").click()
    expect(site.main.locator("h1")).to_have_text("Administrator login")


def test_unknown_page(site):
    site.go("/nothing-here")
    expect(site.main).to_contain_text("Page not found")
    expect(site.header).to_be_visible()


def test_source_catalogue_and_filter(site):
    site.go("/sources")
    expect(site.main.locator(".document")).to_have_count(5)
    site.page.get_by_label("Filter documents").fill("e-commerce")
    expect(site.main.locator(".document")).to_have_count(1)
    site.page.get_by_label("Filter documents").fill("zzzz")
    expect(site.main).to_contain_text("No documents match")
    site.shot("sources")


def test_theme_toggle_is_remembered(browser, base):
    context, visitor = new_site(browser, base, color_scheme="dark")
    visitor.go("/")
    assert visitor.background() == LIGHT  # light is the default
    toggle = visitor.page.get_by_role("switch", name="Dark theme")
    expect(toggle).to_have_attribute("aria-checked", "false")
    toggle.click()
    expect(visitor.page.get_by_role("switch", name="Dark theme")).to_have_attribute("aria-checked", "true")
    assert visitor.background() == DARK
    for path in ("/sources", "/login", "/guidance"):
        visitor.go(path)
        assert visitor.background() == DARK, path
    visitor.shot("dark_guidance")
    visitor.page.get_by_role("switch", name="Dark theme").click()
    visitor.page.reload()
    visitor.main.locator("h1").wait_for()
    assert visitor.background() == LIGHT
    context.close()


# --- sign up and log in -------------------------------------------------------

@pytest.mark.parametrize("path,target", [
    ("/assistant", "/login?next=%2Fassistant"),
    ("/account", "/login?next=%2Faccount"),
    ("/admin", "/admin/login"),
    ("/admin/users", "/admin/login"),
])
def test_protected_pages_redirect_visitors(site, path, target):
    site.go(path)
    expect(site.page).to_have_url(site.base + target)


def test_signup_validation(site):
    site.go("/signup")
    site.button("Create account").click()
    expect(site.main).to_contain_text("Enter your name")
    expect(site.main).to_contain_text("Enter a valid email address")
    site.page.get_by_label("Password", exact=True).fill("secret123")
    site.page.get_by_label("Confirm password", exact=True).fill("different1")
    site.button("Create account").click()
    expect(site.main).to_contain_text("The passwords do not match")
    site.button("Show password").click()
    expect(site.page.get_by_label("Password", exact=True)).to_have_attribute("type", "text")
    site.shot("signup_errors")


def test_signup_signs_in_and_hides_the_token_from_scripts(site):
    site.sign_up("Asha Rao", "asha@example.com")
    expect(site.page).to_have_url(site.base + "/assistant")
    expect(site.header.locator(".account-button")).to_contain_text("Asha Rao")
    expect(site.history).to_contain_text("Your conversations will appear here")
    assert "cg_token" not in site.page.evaluate("() => document.cookie")
    stored = site.page.evaluate("() => JSON.stringify([{...localStorage}, {...sessionStorage}])")
    assert "eyJ" not in stored
    site.shot("assistant_new")


def test_duplicate_signup_and_wrong_password(browser, base):
    context, visitor = new_site(browser, base)
    visitor.sign_up("Someone", "ASHA@example.com")
    expect(visitor.main.get_by_role("alert").first).to_contain_text("Email already registered")
    visitor.log_in("asha@example.com", "wrong-password")
    expect(visitor.main).to_contain_text("Invalid email or password")
    assert visitor.path == "/login"
    visitor.shot("login_error")
    context.close()


def test_login_returns_only_to_pages_on_this_site(browser, base):
    context, visitor = new_site(browser, base)
    visitor.log_in("asha@example.com", path="/login?next=//evil.example")
    expect(visitor.page).to_have_url(base + "/assistant")
    visitor.log_out()
    visitor.log_in("asha@example.com", path="/login?next=%2Faccount")
    expect(visitor.page).to_have_url(base + "/account")
    context.close()


# --- AI assistant -------------------------------------------------------------

def test_complaint_validation_and_examples(site):
    site.go("/assistant")
    site.button("Analyse complaint").click()
    expect(site.main).to_contain_text("Please describe your complaint")
    site.page.get_by_label("Your complaint").fill("short")
    site.button("Analyse complaint").click()
    expect(site.main).to_contain_text("Please add more detail")
    site.main.locator(".examples button").filter(has_text="Delayed delivery").click()
    expect(site.page.get_by_label("Your complaint")).to_have_value(re.compile("furniture"))


def test_unsent_complaint_survives_navigation_and_reload(site):
    site.page.get_by_label("Your complaint").fill("An unsent complaint about a kettle")
    site.nav("About")
    site.nav("AI Assistant")
    expect(site.page.get_by_label("Your complaint")).to_have_value("An unsent complaint about a kettle")
    site.page.reload()
    expect(site.page.get_by_label("Your complaint")).to_have_value("An unsent complaint about a kettle")
    assert site.titles() == []  # typing alone saves nothing


def test_analysis_with_loading_state(site):
    site.submit(PHONE)
    expect(site.main).to_contain_text("Searching the legal knowledge base")
    expect(site.button("Analyse complaint")).to_have_count(0)
    site.shot("loading")
    expect(site.history.locator(".history-item")).to_have_count(1)
    site.answered()
    expect(site.page).to_have_url(re.compile(r"/assistant\?c=\d+$"))
    for heading in ("Complaint category", "Summary of your situation", "Applicable consumer rights",
                    "Relevant legal provisions", "Possible violations", "Recommended actions",
                    "Evidence checklist", "Where to file a complaint", "Complaint draft"):
        expect(site.main.get_by_role("heading", name=heading)).to_be_visible()
    expect(site.main).to_contain_text("Could not match these references to the retrieved passages: Section 999")
    expect(site.history).to_contain_text("Today", ignore_case=True)
    expect(site.history.locator(".history-item.active")).to_have_count(1)
    assert len(site.titles()) == 1
    assert not EMOJI.search(site.page.locator("body").inner_text())
    site.shot("analysis")


def test_sources_with_page_numbers(site):
    site.main.get_by_text(re.compile(r"^Sources: ")).click()
    expect(site.main).to_contain_text("Retrieved legal evidence")
    expect(site.main.locator(".passage-ref").first).to_contain_text(re.compile(r"Source 1 · PDF page \d+"))
    site.page.locator(".passage").first.scroll_into_view_if_needed()
    site.shot("sources_open")


@pytest.mark.parametrize("label,suffix", [("PDF", "pdf"), ("Word", "docx"), ("Text", "txt")])
def test_download_the_edited_draft(site, label, suffix):
    box = site.main.locator(".draft-text")
    box.fill("To the Grievance Officer,\nI paid ₹25,000. Edited line.")
    with site.page.expect_download() as info:
        site.button(label, site.main.locator(".download-row")).click()
    assert info.value.suggested_filename == f"consumer-complaint-draft.{suffix}"
    content = Path(info.value.path()).read_bytes()
    if suffix == "pdf":
        import pymupdf

        with pymupdf.open(stream=content, filetype="pdf") as document:
            text = document[0].get_text()
    elif suffix == "docx":
        from docx import Document

        text = "\n".join(p.text for p in Document(io.BytesIO(content)).paragraphs)
    else:
        text = content.decode("utf-8-sig")
    assert "Edited line." in text and "₹25,000" in text


def test_copy_jump_and_edits_kept(site):
    site.button("Copy", site.main.locator(".download-row")).click()
    assert "Edited line." in site.page.evaluate("() => navigator.clipboard.readText()")
    site.page.evaluate("() => window.scrollTo(0, 0)")
    site.button("Complaint draft", site.page.locator(".chat-bar")).click()
    expect(site.main.locator(".draft-text")).to_be_in_viewport()
    site.shot("draft")
    site.page.reload()
    expect(site.main.locator(".draft-text")).to_have_value(re.compile("Edited line"))


@pytest.mark.parametrize("label,suffix", [("PDF", "pdf"), ("Word", "docx"), ("Text", "txt")])
def test_download_menu_in_the_toolbar(site, label, suffix):
    bar = site.page.locator(".chat-bar")
    bar.get_by_role("button", name="Download", exact=True).click()
    with site.page.expect_download() as info:
        bar.get_by_role("button", name=f"Download as {label}").click()
    assert info.value.suggested_filename == f"consumer-complaint-draft.{suffix}"
    assert Path(info.value.path()).stat().st_size > 20
    expect(bar.get_by_role("button", name=f"Download as {label}")).to_have_count(0)


def test_section_shortcuts(site):
    site.page.locator(".chat-scroll").evaluate("area => area.scrollTo(0, 0)")
    site.main.locator(".jump-list").get_by_role("button", name="Evidence checklist").click()
    expect(site.main.get_by_role("heading", name="Evidence checklist")).to_be_in_viewport()
    assert site.page.evaluate("() => window.scrollY") == 0


def test_suggested_follow_up(site):
    site.button("Can I request a refund?").click()
    expect(site.page.get_by_label("Follow-up question")).to_be_disabled()
    expect(site.main).to_contain_text("Stand-in reply to: Can I request a refund?")
    site.answered()
    expect(site.button("Can I request a refund?")).to_have_count(0)


def test_typed_follow_up_with_keyboard(site):
    box = site.page.get_by_label("Follow-up question")
    box.fill("What proof")
    box.press("Shift+Enter")
    box.type("do I need?")
    expect(box).to_have_value("What proof\ndo I need?")
    box.press("Enter")
    expect(site.main).to_contain_text("Stand-in reply to: What proof")
    site.answered()
    expect(site.main.locator(".message-user")).to_have_count(3)
    expect(box).to_have_value("")
    site.shot("follow_ups")


def test_history_stays_in_view_at_the_end_of_a_conversation(site):
    site.page.evaluate("() => window.scrollTo(0, 0)")
    site.page.locator(".chat-scroll").evaluate("area => area.scrollTo(0, area.scrollHeight)")
    for control in (site.button("New conversation", site.history),
                    site.page.get_by_label("Search conversations"),
                    site.main.locator(".chat-title"),
                    site.page.get_by_label("Follow-up question")):
        expect(control).to_be_in_viewport()
    site.page.locator("#site-footer").scroll_into_view_if_needed()
    expect(site.page.locator("#site-footer")).to_be_in_viewport()  # footer is reachable
    site.page.evaluate("() => window.scrollTo(0, 0)")


def test_new_replies_do_not_move_the_page(site):
    site.page.evaluate("() => window.scrollTo(0, 0)")
    site.button("Can the seller refuse a replacement?").evaluate("button => button.click()")
    expect(site.main).to_contain_text("Stand-in reply to: Can the seller refuse a replacement?")
    site.answered()
    site.page.wait_for_timeout(900)  # smooth scrolling
    assert site.page.evaluate("() => window.scrollY") == 0
    expect(site.main.locator(".message-assistant").last).to_be_in_viewport()
    expect(site.button("New conversation", site.history)).to_be_in_viewport()
    expect(site.main.locator(".chat-title")).to_be_in_viewport()
    heights = site.page.evaluate(
        "() => ['.history', '.assistant'].map(s => document.querySelector(s).offsetHeight)")
    assert heights[0] == heights[1]  # the history panel fills the column
    site.shot("after_reply")


def test_markup_in_questions_is_shown_as_text(site):
    attack = '<img src=x onerror=alert(1)> [click](javascript:alert(2))'
    box = site.page.get_by_label("Follow-up question")
    box.fill(attack)
    box.press("Enter")
    expect(site.main.locator(".message-assistant")).to_have_count(5)
    expect(site.main).to_contain_text("<img src=x onerror=alert(1)>")
    assert site.main.locator(".answer img, .user-text img, .prose img").count() == 0
    assert site.main.locator('a[href^="javascript"]').count() == 0
    assert not _PROBLEMS


def test_reload_and_navigation_restore_the_conversation(site):
    site.page.reload()
    site.answered()
    expect(site.main.locator(".message-user")).to_have_count(5)
    site.nav("Complaint Guidance")
    site.nav("AI Assistant")
    expect(site.page).to_have_url(re.compile(r"\?c=\d+$"))
    expect(site.main.locator(".message-user")).to_have_count(5)


def test_new_conversation(site):
    site.button("New conversation", site.history).click()
    expect(site.main.get_by_role("heading", name="Describe your complaint")).to_be_visible()
    assert site.path == "/assistant"
    expect(site.page.get_by_label("Your complaint")).to_have_value("")
    assert len(site.titles()) == 1


def test_error_then_retry_without_duplicates(site):
    site.submit(SOFA + " SIMULATE-QUOTA")
    expect(site.main).to_contain_text("quota has been reached")
    expect(site.history.locator(".history-item")).to_have_count(2)
    site.shot("quota_error")
    site.button("Generate response").click()
    site.answered()
    expect(site.main.locator(".message-user")).to_have_count(1)
    assert len(site.titles()) == 2


def test_newest_first_and_reopen_old(site):
    titles = site.titles()
    assert titles[0].startswith("Sofa") and titles[1].startswith("Smartphone")
    site.history.get_by_role("link", name=re.compile("^Smartphone")).click()
    expect(site.main.locator(".message-user")).to_have_count(5)
    expect(site.history.locator(".history-item.active")).to_contain_text("Smartphone")


def test_search(site):
    box = site.page.get_by_label("Search conversations")
    box.fill("sofa")
    expect(site.history.locator(".history-item")).to_have_count(1)
    box.fill("zzzz")
    expect(site.history).to_contain_text("No conversations match")
    box.fill("")
    expect(site.history.locator(".history-item")).to_have_count(2)


def test_rename(site):
    site.row_action("Smartphone", "Rename")
    dialog = site.page.get_by_role("dialog")
    dialog.get_by_label("Title").fill("   ")
    site.button("Save", dialog).click()
    expect(dialog).to_contain_text("Enter a title")
    dialog.get_by_label("Title").fill("Phone <b>warranty</b> claim")
    site.button("Save", dialog).click()
    expect(site.main.locator(".chat-title")).to_have_text("Phone <b>warranty</b> claim")
    expect(site.history).to_contain_text("Phone <b>warranty</b> claim")


def test_delete_needs_confirmation(site):
    site.row_action("Sofa", "Delete")
    site.shot("delete_confirm")
    site.button("Cancel", site.page.get_by_role("dialog")).click()
    expect(site.history.locator(".history-item")).to_have_count(2)
    site.row_action("Sofa", "Delete")
    site.button("Delete", site.page.get_by_role("dialog")).click()
    expect(site.history.locator(".history-item")).to_have_count(1)
    expect(site.main.locator(".message-user")).to_have_count(5)  # the open one stays


def test_deleting_the_open_conversation(site):
    site.button("New conversation", site.history).click()
    site.submit("My washing machine stopped working within the warranty period.")
    site.answered()
    site.row_action("Washing", "Delete")
    site.button("Delete", site.page.get_by_role("dialog")).click()
    expect(site.main.get_by_role("heading", name="Describe your complaint")).to_be_visible()
    assert site.path == "/assistant"
    expect(site.history.locator(".history-item")).to_have_count(1)  # the list reloads


def test_double_click_sends_once(site):
    site.page.get_by_label("Your complaint").fill("A mixer grinder arrived broken and the shop will not help.")
    site.button("Analyse complaint").dblclick()
    site.answered()
    assert len(site.titles()) == 2
    expect(site.main.locator(".message-user")).to_have_count(1)


def test_leaving_while_an_answer_is_prepared(site):
    site.button("New conversation", site.history).click()
    site.submit("A courier lost my parcel and refuses to compensate me at all.")
    site.nav("About")
    expect(site.main.locator("h1")).to_have_text("About ConsumerGuard AI")
    site.page.wait_for_timeout(3500)
    assert site.path == "/about"  # the finished request does not pull the user back
    site.nav("AI Assistant")
    expect(site.history.locator(".history-item")).to_have_count(3)
    site.history.get_by_role("link", name=re.compile("courier", re.I)).click()
    site.answered()
    expect(site.main.locator(".message-assistant")).to_have_count(1)


def test_starting_fresh_while_an_answer_is_prepared(site):
    site.button("New conversation", site.history).click()
    site.submit("A hotel charged me twice for the same booking and will not refund.")
    site.button("New conversation", site.history).click()
    box = site.page.get_by_label("Your complaint")
    box.fill("The next thing I want to ask about")
    expect(site.history.locator(".history-item")).to_have_count(4)
    site.page.wait_for_timeout(3500)
    assert site.path == "/assistant"
    expect(box).to_have_value("The next thing I want to ask about")


def test_history_can_be_hidden_and_stays_hidden(site):
    site.button("Hide history").click()
    expect(site.history).to_be_hidden()
    expect(site.button("New conversation")).to_be_visible()
    site.shot("history_hidden")
    site.page.reload()
    expect(site.button("Show history")).to_be_visible()
    site.button("Show history").click()
    expect(site.history).to_be_visible()


def test_account_page(site):
    site.page.locator(".account-button").click()
    site.header.get_by_role("link", name="My account").click()
    expect(site.main).to_contain_text("asha@example.com")
    expect(site.main.get_by_role("row", name=re.compile("Saved conversations"))).to_contain_text("4")
    site.shot("account")


# --- sessions and privacy -----------------------------------------------------

def test_logout_then_login_restores_history(site):
    site.go("/assistant")
    site.page.get_by_label("Your complaint").fill("Private unsent text")
    site.log_out()
    assert site.path == "/"
    site.page.reload()
    expect(site.header.get_by_role("link", name="Log in")).to_be_visible()
    site.go("/assistant")
    expect(site.page).to_have_url(re.compile("/login"))
    site.log_in("asha@example.com")
    expect(site.history.locator(".history-item")).to_have_count(4)
    expect(site.page.get_by_label("Your complaint")).to_have_value("")


def test_another_user_sees_nothing(site, browser, base):
    first = site.page.locator(".history-item a").last.get_attribute("href")
    context, other = new_site(browser, base)
    other.sign_up("Ravi", "ravi@example.com")
    expect(other.history).to_contain_text("Your conversations will appear here")
    other.go(first)
    expect(other.page.locator(".toast")).to_contain_text("not found")
    expect(other.main).not_to_contain_text("smartphone online")
    other.go("/admin")
    expect(other.page).to_have_url(base + "/admin/login")
    expect(other.main).to_contain_text("not an administrator account")
    context.close()


def test_expired_session_asks_to_log_in_again(browser, base):
    context, visitor = new_site(browser, base)
    visitor.log_in("ravi@example.com")
    expect(visitor.history).to_contain_text("Your conversations will appear here")
    visitor.page.get_by_label("Your complaint").fill("Ravi's private unsent complaint")
    context.clear_cookies()
    visitor.button("Analyse complaint").click()
    expect(visitor.page).to_have_url(re.compile("/login"))
    expect(visitor.page.locator(".toast")).to_contain_text("session has ended")
    # A different account in the same tab starts clean.
    visitor.sign_up("Meena", "meena@example.com")
    expect(visitor.page.get_by_label("Your complaint")).to_have_value("")
    context.close()


# --- administrator ------------------------------------------------------------

@pytest.fixture(scope="module")
def admin(browser, base):
    context, instance = new_site(browser, base)
    yield instance
    context.close()


def test_admin_login_rejects_others(admin):
    admin.admin_log_in("asha@example.com", "secret123")
    expect(admin.main).to_contain_text("does not have administrator access")
    expect(admin.button("Log in to dashboard")).to_be_visible()
    admin.admin_log_in("admin@example.com", "wrong-password")
    expect(admin.main).to_contain_text("Invalid email or password")
    admin.shot("admin_login")


def test_admin_overview(admin):
    admin.admin_log_in("admin@example.com", "admin-pass-123")
    expect(admin.page).to_have_url(admin.base + "/admin")
    expect(admin.main.locator(".stats")).to_contain_text("Indexed passages")
    expect(admin.main.locator(".stats")).to_contain_text("585")
    expect(admin.main).not_to_contain_text("smartphone")
    expect(admin.main.locator(".bars li")).to_have_count(5)
    expect(admin.page.locator('.admin-menu nav a[aria-current="page"]')).to_have_text("Overview")
    admin.page.wait_for_timeout(300)
    admin.shot("admin_overview")


def test_admin_upload_search_and_remove(admin, tmp_path):
    menu = admin.page.locator(".admin-menu")
    menu.get_by_role("link", name="Documents").click()
    expect(admin.main.locator("tbody tr")).to_have_count(5)
    admin.main.get_by_label("Search documents").fill("e-commerce")
    expect(admin.main.locator("tbody tr")).to_have_count(1)
    admin.main.get_by_label("Search documents").fill("")
    admin.button("Upload document").click()
    admin.shot("admin_upload")
    admin.button("Upload and index").click()
    expect(admin.main).to_contain_text("Choose a file and enter its title")
    circular = tmp_path / "zebra_circular.txt"
    circular.write_text("A zebra voucher holder is entitled to a refund within seven days.", encoding="utf-8")
    admin.page.get_by_label("Document file").set_input_files(str(circular))
    admin.page.get_by_label("Document title").fill("Zebra Circular")
    admin.button("Upload and index").click()
    expect(admin.main).to_contain_text("Indexed zebra_circular.txt")
    expect(admin.main.locator("tbody tr")).to_have_count(6)
    admin.shot("admin_documents", full=True)

    menu.get_by_role("link", name="Retrieval diagnostics").click()
    admin.page.get_by_label("Query").fill("zebra voucher refund")
    admin.button("Run retrieval").click()
    expect(admin.main.locator(".diagnostic").first).to_contain_text("zebra_circular.txt")
    admin.shot("admin_diagnostics")

    menu.get_by_role("link", name="Documents").click()
    admin.button("Remove Zebra Circular").click()
    admin.button("Cancel", admin.page.get_by_role("dialog")).click()
    expect(admin.main.locator("tbody tr")).to_have_count(6)
    admin.button("Remove Zebra Circular").click()
    admin.button("Remove", admin.page.get_by_role("dialog")).click()
    expect(admin.main.locator("tbody tr")).to_have_count(5)


def test_admin_reingest(admin):
    admin.page.locator(".admin-menu").get_by_role("link", name="Maintenance").click()
    admin.button("Re-ingest documents").click()
    admin.button("Re-ingest documents", admin.page.get_by_role("dialog")).click()
    expect(admin.main).to_contain_text("Re-ingestion complete", timeout=240_000)
    expect(admin.main.locator(".output")).to_contain_text("INGESTION COMPLETE")
    admin.shot("admin_maintenance", full=True)


def test_admin_users_and_logout(admin):
    admin.page.locator(".admin-menu").get_by_role("link", name="Users").click()
    expect(admin.main.locator("tbody")).to_contain_text("asha@example.com")
    admin.shot("admin_users")
    admin.main.get_by_label("Search users").fill("ravi")
    expect(admin.main.locator("tbody tr")).to_have_count(1)
    admin.button("Log out", admin.page.locator(".admin-menu")).click()
    expect(admin.page).to_have_url(admin.base + "/admin/login")
    expect(admin.button("Log in to dashboard")).to_be_visible()
    admin.go("/admin")
    expect(admin.page).to_have_url(admin.base + "/admin/login")


# --- small screens ------------------------------------------------------------

@pytest.mark.parametrize("width,height,label", [
    (320, 640, "tiny"), (390, 844, "phone"), (820, 1180, "tablet"), (1024, 768, "small_laptop"),
])
def test_small_screens(browser, base, width, height, label):
    context, small = new_site(browser, base, viewport={"width": width, "height": height})
    for path in PUBLIC:
        small.go(path)
        assert small.overflow() <= 1, f"{label} {path}"
    small.go("/")
    small.shot(f"{label}_home")
    menu = small.header.get_by_role("button", name="Menu")
    expect(small.page.locator("#main-nav")).to_be_hidden()
    menu.click()
    expect(small.page.locator("#main-nav")).to_be_visible()
    small.shot(f"{label}_menu")
    small.nav("Legal Sources")
    expect(small.page.locator("#main-nav")).to_be_hidden()
    expect(small.main.locator("h1")).to_contain_text("legal sources")

    small.log_in("asha@example.com")
    expect(small.page).to_have_url(base + "/assistant")
    if width <= 900:
        expect(small.history).to_be_hidden()
        small.button("History").click()
    expect(small.history).to_be_visible()
    small.shot(f"{label}_history")
    small.history.get_by_role("link", name=re.compile("^Phone")).click()
    small.answered()
    if width <= 900:
        expect(small.history).to_be_hidden()  # the drawer closes after choosing
    small.main.get_by_text(re.compile(r"^Sources: ")).first.click()
    assert small.overflow() <= 1
    small.shot(f"{label}_conversation")
    small.go("/account")
    assert small.overflow() <= 1
    context.close()


@pytest.mark.parametrize("width", [320, 820])
def test_admin_on_small_screens(browser, base, width):
    context, small = new_site(browser, base, viewport={"width": width, "height": 800})
    small.admin_log_in("admin@example.com", "admin-pass-123")
    expect(small.main.locator(".stats")).to_be_visible()
    for path in ("/admin", "/admin/documents", "/admin/maintenance", "/admin/diagnostics", "/admin/users"):
        small.go(path)
        small.page.wait_for_load_state("networkidle")
        assert small.overflow() <= 1, f"{width} {path}"
    small.go("/admin")
    menu = small.page.locator(".admin-menu")
    expect(menu).to_be_hidden()
    small.button("Admin menu").click()
    expect(menu).to_be_visible()
    small.page.wait_for_timeout(300)
    small.shot(f"admin_menu_{width}")
    menu.get_by_role("link", name="Users").click()
    expect(menu).to_be_hidden()
    expect(small.main.locator("tbody")).to_contain_text("asha@example.com")
    small.go("/admin")
    expect(small.main.locator(".stats")).to_be_visible()
    small.shot(f"admin_{width}")
    context.close()


# --- last ---------------------------------------------------------------------

def test_no_script_or_security_policy_errors():
    assert _PROBLEMS == []


def test_server_outage_shows_a_message(site):
    """Runs last: it stops the server."""
    site.go("/assistant")
    expect(site.history.locator(".history-item")).to_have_count(4)
    _SERVER["process"].terminate()
    _SERVER["process"].wait(timeout=15)
    site.button("New conversation", site.history).click()
    expect(site.history).to_contain_text("Cannot reach the ConsumerGuard server")
    site.submit("The kettle I bought stopped working after one day.")
    expect(site.main.locator(".chat-content")).to_contain_text("Cannot reach the ConsumerGuard server")
    expect(site.page.get_by_label("Your complaint")).to_have_value(re.compile("kettle"))
    site.shot("offline")
