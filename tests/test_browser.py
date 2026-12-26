"""The page itself, in a real browser: start page, lab, optimizer cards, links, phone layout.

Needs Playwright with Chromium (pip install -e ".[browser]" && playwright install chromium); skipped without it.
"""
import threading

from http.server import ThreadingHTTPServer

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from zto.lab.server import Handler  # noqa: E402

READY = "document.getElementById('engine').textContent==='Ready' && typeof S!=='undefined' && S[K] && S[K].runs.every((r,i)=>r||S[K].failed[i])"
ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


@pytest.fixture(scope="module")
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch(args=ARGS)
        except Exception as error:  # Playwright installed, Chromium not
            pytest.skip(f"no Chromium for Playwright: {error}")
        yield chromium
        chromium.close()


def page_of(browser, phone=False):
    size = {"width": 390, "height": 844} if phone else {"width": 1440, "height": 900}
    page = browser.new_context(viewport=size, is_mobile=phone, has_touch=phone).new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(e.message))
    return page


def test_a_first_visit_starts_at_the_three_doors(site, browser):
    page = page_of(browser)
    page.goto(site)
    page.wait_for_selector("#home:not([hidden])")
    assert page.locator(".door").count() == 3 and page.evaluate("location.hash") == "#home"
    assert not page.evaluate("document.querySelector('#tabs a[aria-current]')")
    page.click(".door:has-text('Experiment')")
    page.wait_for_function(READY, timeout=120_000)
    assert page.evaluate("document.body.classList.contains('booting')") is False
    assert page.errors == []


def test_the_lab_groups_its_experiments_and_reports_dice(site, browser):
    page = page_of(browser)
    page.goto(site + "#network")
    page.wait_for_function(READY, timeout=120_000)
    groups = page.eval_on_selector_all(".lgroup>span", "s => s.map(e => e.textContent)")
    assert groups[:3] == ["Why they differ", "Rates and batches", "Medical data"]
    page.click("text=Small lesion")
    page.wait_for_function(READY, timeout=240_000)
    page.evaluate("playing=false; clock=1; paint()")
    texts = page.eval_on_selector_all(".panel .now", "s => s.map(e => e.textContent)")
    assert all("of 40 positives" in t for t in texts), texts
    assert page.locator("#hint.callout").count() == 1 and page.locator(".ecekey li").count() == 5
    assert page.errors == []


def test_cards_have_tabs_with_their_own_links(site, browser):
    page = page_of(browser)
    page.goto(site + "#optimizers/adam/rule")
    page.wait_for_selector("#tab-rule[aria-selected=true]")
    assert page.is_visible("#pane-rule") and not page.is_visible("#pane-overview")
    page.focus("#tab-rule")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("location.hash") == "#optimizers/adam/practice"
    page.click(".tnode[data-key=momentum]")
    assert page.evaluate("location.hash") == "#optimizers/momentum/practice"  # the tab stays, to compare like with like
    page.click("#tab-code")
    assert "torch.optim.SGD" in page.inner_text(".torch")
    page.click("#tab-rule")
    page.locator("#pane-rule mi.symbol").first.hover()
    page.wait_for_selector(".symtip:not([hidden])")  # every symbol says what it is
    page.locator("#pane-rule .dbtn").first.click()
    page.wait_for_selector("dialog.sheet[open]")
    assert "speed" in page.inner_text(".sheet h3") and page.locator(".sheet .castchip").count() >= 2
    while page.inner_text(".sheet .next") != "Done":  # step by step, then a question
        page.click(".sheet .next")
    page.click(".sheet .opt >> nth=0")
    assert page.locator(".sheet .opt.right").count() == 1 and page.inner_text(".sheet .verdict")
    page.keyboard.press("Escape")
    assert not page.is_visible("dialog.sheet") and page.is_visible(".reviewbtn")  # the question is now in the review deck
    assert page.errors == []


def test_an_experiment_travels_as_a_link(site, browser):
    page = page_of(browser)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.goto(site + "#network")
    page.wait_for_function(READY, timeout=120_000)
    page.click("text=Real data: breast cancer")
    page.wait_for_function(READY, timeout=240_000)
    page.click("#share")
    link = page.evaluate("navigator.clipboard.readText()")
    other = page_of(browser)
    other.goto(link)
    other.wait_for_function(READY, timeout=240_000)
    assert other.evaluate("S[K].P.title") == "Breast cancer (real data)"
    assert other.errors == []


def test_on_a_phone_the_panels_come_first(site, browser):
    page = page_of(browser, phone=True)
    page.goto(site + "#network")
    page.wait_for_function(READY, timeout=120_000)
    assert not page.is_visible(".lgroup") and page.is_visible(".labsbox>summary")
    assert page.evaluate("document.getElementById('editor').classList.contains('folded')") and not page.is_visible("#preset")
    page.click("#fold")
    assert page.is_visible("#preset")
    assert page.evaluate("document.documentElement.scrollWidth") <= 390  # nothing sticks out sideways
    page.goto(site + "#optimizers/adam")
    page.wait_for_selector("#treemap.list")
    assert page.evaluate("getComputedStyle(document.getElementById('treemap')).display") == "flex"
    assert page.errors == []


def test_the_lab_guide_opens_a_sheet_with_the_methods_own_letters(site, browser):
    page = page_of(browser)
    page.goto(site + "#tour")
    page.wait_for_function(READY, timeout=120_000)
    page.click("#gtabs button >> nth=2")  # the third method's card
    button = page.locator("#gcard .dbtn").first
    button.click()
    page.wait_for_selector("dialog.sheet[open]")
    assert page.inner_text(".sheet h3") and page.locator(".sheet .viz, .sheet .bigeq").count() >= 1
    page.keyboard.press("Escape")
    page.goto(site + "#maze")
    page.wait_for_function(READY, timeout=120_000)
    titles = page.eval_on_selector_all("#gtabs button", "bs => bs.map(b => b.textContent)")
    k = next(i for i, t in enumerate(titles) if "A*" in t)
    page.click(f"#gtabs button >> nth={k}")
    page.locator("#gcard mi[data-symbol=g]").first.hover()
    page.wait_for_selector(".symtip:not([hidden])")
    assert "price paid" in page.inner_text(".symtip")  # in A*, g is the price so far, not a slope
    assert page.errors == []
