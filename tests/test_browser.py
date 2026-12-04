"""Browser tests for the release 3 interface: the seven beat judged demo driven through the real UI.

Skipped automatically when Playwright or Chromium is unavailable. Starts its own server in demo mode on a
free port with a temporary database, and stops it when the module finishes. Synthetic data only.
Set CONTINUUM_SCREENSHOTS=1 to also write the screenshot set into screenshots/.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover
    sync_playwright = None

SHOTS = os.path.join(ROOT, "screenshots")
BANNER = "NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY."
NOT_RECORDED = "Not recorded in CONTINUUM. Follow the existing clinical process."
WANT_SHOTS = os.environ.get("CONTINUUM_SCREENSHOTS") == "1"


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="module")
def browser():
    if sync_playwright is None:
        pytest.skip("Playwright is not installed")
    pw = sync_playwright().start()
    try:
        b = pw.chromium.launch()
    except Exception as e:  # pragma: no cover
        pw.stop()
        pytest.skip(f"Chromium is not available: {e}")
    yield b
    b.close()
    pw.stop()


@pytest.fixture(scope="module")
def server():
    import httpx
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    db = os.path.join(tempfile.mkdtemp(prefix="continuum_browser_"), "browser.db")
    env = dict(os.environ, CONTINUUM_DEMO="1", CONTINUUM_DB=db)
    subprocess.run([sys.executable, "-m", "continuum.app.seed"], env=env, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "continuum.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                            env=env, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                httpx.get(base + "/api/demo-accounts", timeout=1)
                break
            except Exception:
                time.sleep(0.1)
        yield base
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def _stage(base):
    import httpx
    from scripts.demo_stage import stage
    state, _ = stage(lambda: httpx.Client(base_url=base, timeout=30), out=lambda *_: None)
    return state


def _page(browser, base, uid, width=1440, height=900, errors=None):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    if errors is not None:
        page.on("pageerror", lambda e: errors.append(str(e)))
    if uid:
        ctx.request.post(base + "/api/login", data={"user_id": uid})
    page.goto(base)
    if uid:
        page.wait_for_selector(".tab")
    return ctx, page


def _shot(page, name):
    if WANT_SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(SHOTS, name + ".png"))


def _tab(page, key):
    page.click(f'.tab[data-tab="{key}"]')
    page.wait_for_selector(f'#view[data-tab="{key}"]')


def test_seven_beats_through_the_interface(browser, server):
    _stage(server)
    errors = []
    ctx, page = _page(browser, server, "u_referrer", errors=errors)
    t0 = time.monotonic()
    marks = []

    def beat(n, text):
        assert page.locator(".banner").inner_text().strip() == BANNER
        marks.append({"beat": n, "seconds": round(time.monotonic() - t0, 2), "checked": text})

    # Beat 1: source beside candidates; confirm heart rate individually.
    _tab(page, "work")
    page.wait_for_selector(".source-text mark")
    hr = page.locator('li.cand[aria-label^="Observation hr"]')
    assert hr.count() == 1 and "Text found in source" in hr.inner_text()
    _shot(page, "desktop_referrer_capture_review")
    hr.locator('button:has-text("Confirm value")').click()
    page.wait_for_function("() => !document.querySelector('li.cand[aria-label^=\"Observation hr\"]')")
    assert page.locator("li.cand").count() == 1
    beat(1, "heart rate confirmed with its own Confirm value control")

    # Beat 2: allergy missing, listed once for two teams; replace the unsupported candidate manually.
    _tab(page, "packages")
    missing = page.locator(".comp-missing").inner_text()
    assert "Allergy" in missing and "Receiving team and Retrieval team" in missing
    _tab(page, "work")
    allergy = page.locator('li.cand[aria-label^="Allergy"]')
    assert "Text not found in source" in allergy.inner_text()
    assert allergy.locator('button:has-text("Confirm value")').is_disabled()
    allergy.locator('button:has-text("Enter manual value")').click()
    page.fill("#f-value", "Penicillin, rash, reported by patient")
    page.click("#dlg-ok")
    page.wait_for_selector(".empty-cands")
    beat(2, "allergy gap shown once, unsupported candidate replaced by a manual value")

    # Beat 3: three drafts, one release.
    _tab(page, "packages")
    assert page.locator("[data-pick]:checked").count() == 3
    _shot(page, "desktop_referrer_packages")
    page.click('[data-a="release"]')
    page.wait_for_function("() => document.querySelectorAll('.pkg .p-ok').length >= 3 && !document.querySelector('[data-pick]')")
    beat(3, "three packages released by one action")

    # Beat 4: demo control acknowledges as each recipient.
    page.click("#dack")
    page.wait_for_selector('#toast:has-text("3 acknowledgements recorded")')
    beat(4, "three acknowledgements recorded through the labelled demo control")

    # Beat 5: correct ondansetron from 4 mg to 8 mg.
    _tab(page, "work")
    page.click('button[aria-label="Correct Medication given ondansetron"]')
    page.fill("#f-value", "ondansetron 8 mg IV at 09:25")
    assert page.is_checked("#f-reviewed")
    page.click("#dlg-ok")
    beat(5, "correction recorded")

    # Beat 6: the blast radius opens on its own and explains the result.
    page.wait_for_selector('#view[data-tab="blast"] .bx-caption')
    cap = page.locator(".bx-caption").inner_text()
    assert "Retrieval team and Receiving team read medication given" in cap and "Transfer coordinator does not" in cap
    assert page.locator(".bx-pkg.is-affected").count() == 2 and page.locator(".bx-pkg.is-calm").count() == 1
    assert "Unchanged, acknowledgement preserved" in page.locator(".bx-pkg.is-calm").inner_text()
    page.wait_for_function("() => document.querySelectorAll('#bx-wires path.w-dep').length === 2")
    page.click(".bx-pkg.is-calm")
    assert "does not read medication given" in page.locator(".bx-why").inner_text()
    beat(6, "retrieval and receiving affected, coordinator unchanged, from engine data")

    # Beat 7: release version 2 to the affected teams; receiving acknowledges; clock advance makes retrieval overdue.
    _tab(page, "packages")
    assert page.locator("[data-pick]:checked").count() == 2
    page.click('[data-a="release"]')
    page.wait_for_function("() => !document.querySelector('[data-pick]')")
    page.click("#dack2")
    page.wait_for_selector('#toast:has-text("1 acknowledgements recorded")')
    page.click("#adv")
    page.wait_for_selector('#attention:has-text("Retrieval team acknowledgement overdue")')
    assert page.locator(".atts").inner_text().count(NOT_RECORDED) == 2
    beat(7, "version 2 released to two teams, retrieval overdue, clinical acceptance not recorded")
    total = round(time.monotonic() - t0, 2)

    assert errors == [], errors
    os.makedirs(SHOTS, exist_ok=True)
    with open(os.path.join(SHOTS, "rehearsal.json"), "w") as fh:
        json.dump({"what": "Scripted browser rehearsal of the seven beat demo through the real interface, machine speed, no narration",
                   "viewport": "1440x900", "total_seconds": total, "beats": marks}, fh, indent=2)
    ctx.close()


def test_status_labels_and_roles_after_demo(browser, server):
    errors = []
    for uid, expect in [("u_coord", "Worklist"), ("u_retrieval", "Acknowledge version 2"), ("u_receiving", "Acknowledged version 2")]:
        ctx, page = _page(browser, server, uid, errors=errors)
        page.wait_for_selector("#v-worklist .wl, #v-worklist .empty")
        body = page.locator("body").inner_text()
        assert expect in body
        assert "Refreshes every 2 seconds" in body
        assert "verified" not in body.lower()
        ctx.close()
    assert errors == [], errors


def test_small_viewport_has_no_horizontal_overflow(browser, server):
    errors = []
    for uid in ["u_referrer", "u_coord", "u_retrieval", "u_receiving"]:
        ctx, page = _page(browser, server, uid, 390, 844, errors=errors)
        for key in page.eval_on_selector_all(".tab", "els => els.map(e => e.dataset.tab)"):
            _tab(page, key)
            page.wait_for_timeout(250)
            over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert over <= 0, f"{uid} {key} overflows by {over}px"
        ctx.close()
    assert errors == [], errors


def test_intelligence_panel_handles_missing_routes(browser, server):
    """On a build without the intelligence routes the panel says so and nothing else breaks."""
    import httpx
    c = httpx.Client(base_url=server)
    c.post("/api/login", json={"user_id": "u_referrer"})
    real = c.get("/api/intelligence/status").status_code
    errors = []
    ctx, page = _page(browser, server, "u_referrer", errors=errors)
    page.wait_for_selector("#intel .side-sec")
    if real == 404:
        assert "Offline workflow assistance is unavailable in this build" in page.locator("#intel").inner_text()
    else:
        mode = c.get("/api/intelligence/status").json()["assistant_mode"]
        assert mode in page.locator("#intel-mode").inner_text()
    _tab(page, "packages")
    assert page.locator(".pkg").count() == 3
    assert errors == [], errors
    ctx.close()


def test_intelligence_panel_against_contract(browser, server):
    """Contract shaped responses supplied by route interception in the test only; never in application code."""
    status = {"extraction_mode": "Recorded extraction", "assistant_mode": "Offline workflow assistance", "live_enabled": False, "model": None,
              "model_source": None, "budget": {"cap_usd": 2.0, "spent_usd": 0.0, "requests": 0, "request_cap": 60, "pricing_verified": True}, "last_error": None}
    sugg = [{"intent": "unaffected", "label": "Why did the coordinator package not change?"}, {"intent": "missing", "label": "What information is still missing?"}]
    answer = {"mode": "Offline workflow assistance", "answer": "The coordinator package does not read medication given.\n- Its version 1 stands.",
              "facts": [{"label": "Affected packages", "value": "2 of 3"}],
              "references": [{"type": "change", "id": "latest", "label": "Open the blast radius", "tab": "blast"}],
              "limitation": None, "fallback_reason": None, "usage": None}
    errors = []
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/api/intelligence/status", lambda r: r.fulfill(json=status))
    page.route("**/intelligence/suggestions", lambda r: r.fulfill(json=sugg))
    page.route("**/intelligence/ask/stream", lambda r: r.fulfill(status=404, json={"error": "not_found", "detail": "Not Found"}))
    page.route("**/intelligence/ask", lambda r: r.fulfill(json=answer))
    ctx.request.post(server + "/api/login", data={"user_id": "u_referrer"})
    page.goto(server)
    page.wait_for_selector(".sugg-btn")
    assert "Offline workflow assistance" in page.locator("#intel-mode").inner_text()
    page.click('.sugg-btn[data-intent="unaffected"]')
    page.wait_for_selector(".intel-answer li")
    text = page.locator(".intel-answer").inner_text()
    assert "does not read medication given" in text and "2 of 3" in text
    _shot(page, "desktop_intelligence_panel")
    page.click('[data-ref="0"]')
    page.wait_for_selector('#view[data-tab="blast"]')
    assert errors == [], errors
    ctx.close()


@pytest.mark.skipif(not WANT_SHOTS, reason="screenshots only when CONTINUUM_SCREENSHOTS=1")
def test_capture_screenshot_set(browser, server):
    ctx, page = _page(browser, server, None)
    page.wait_for_selector(".acct")
    _shot(page, "desktop_login")
    ctx.close()
    for w, h, tag in [(1440, 900, "desktop"), (390, 844, "mobile")]:
        if tag == "mobile":
            ctx, page = _page(browser, server, None, w, h)
            page.wait_for_selector(".acct")
            page.screenshot(path=os.path.join(SHOTS, "mobile_login.png"), full_page=True)
            ctx.close()
        for uid, name in [("u_referrer", "referrer"), ("u_coord", "coordinator"), ("u_retrieval", "retrieval"), ("u_receiving", "receiving")]:
            ctx, page = _page(browser, server, uid, w, h)
            for key in page.eval_on_selector_all(".tab", "els => els.map(e => e.dataset.tab)"):
                _tab(page, key)
                page.wait_for_timeout(1500 if key == "blast" else 500)
                if key == "trail" and page.locator('[data-a="receipt"]').count():
                    page.locator('[data-a="receipt"]').first.click()
                    page.wait_for_selector(".lineage")
                    if page.locator('[data-a="verify"]').count():
                        page.click('[data-a="verify"]')
                        page.wait_for_selector(".audit .note")
                page.screenshot(path=os.path.join(SHOTS, f"{tag}_{name}_{key}.png"), full_page=(tag == "mobile"))
            if tag == "mobile" and uid == "u_referrer":
                page.click("#drawer")
                page.wait_for_timeout(500)
                page.screenshot(path=os.path.join(SHOTS, "mobile_referrer_drawer.png"))
            ctx.close()
    ctx, page = _page(browser, server, "u_referrer", 1920, 1080)
    page.click("#present")
    _tab(page, "blast")
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SHOTS, "presentation_1080p_blast.png"))
    _tab(page, "packages")
    page.wait_for_timeout(500)
    page.screenshot(path=os.path.join(SHOTS, "presentation_1080p_packages.png"))
    page.click("#present")
    ctx.close()


def test_intelligence_streaming_when_flag_is_true(browser, server):
    status = {"extraction_mode": "Recorded extraction", "assistant_mode": "Offline workflow assistance", "live_enabled": False, "model": None,
              "model_source": None, "streaming": True, "budget": {"cap_usd": 2.0, "spent_usd": 0.0, "requests": 0, "request_cap": 60, "pricing_verified": True}, "last_error": None}
    sse = ('event: meta\ndata: {"mode": "Offline workflow assistance", "facts": [], "references": []}\n\n'
           'event: delta\ndata: {"text": "Two packages read medication given."}\n\n'
           'event: done\ndata: {"usage": null, "limitation": null, "fallback_reason": null}\n\n')
    calls = []
    errors = []
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/api/intelligence/status", lambda r: r.fulfill(json=status))
    page.route("**/intelligence/suggestions", lambda r: r.fulfill(json=[{"intent": "unaffected", "label": "Why did one package not change?"}]))
    page.route("**/intelligence/ask/stream", lambda r: (calls.append("stream"), r.fulfill(status=200, headers={"content-type": "text/event-stream"}, body=sse))[1])
    page.route("**/intelligence/ask", lambda r: (calls.append("plain"), r.fulfill(json={}))[1])
    ctx.request.post(server + "/api/login", data={"user_id": "u_referrer"})
    page.goto(server)
    page.click(".sugg-btn")
    page.wait_for_selector('.intel-answer:has-text("Two packages read medication given.")')
    assert calls == ["stream"]
    assert errors == [], errors
    ctx.close()


def test_guest_welcome_start_and_end(browser, server):
    """Guest sandbox flow against route interception; the real backend may not have guest routes on this branch."""
    st = {"has": False, "starts": []}
    errors = []
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/api/guest/status", lambda r: r.fulfill(json={"guest_mode": True, "has_sandbox": st["has"], "notice": "Sandbox notice from the server.", "minutes_left": 30}))

    def start(route):
        staged = json.loads(route.request.post_data or "{}").get("staged")
        st["starts"].append(staged)
        if staged:
            return route.fulfill(status=422, json={"error": "invalid", "detail": "staged not available"})
        st["has"] = True
        route.fulfill(json={"ok": True})

    def end(route):
        st["has"] = False
        route.fulfill(json={"ok": True})
    page.route("**/api/guest/start", start)
    page.route("**/api/guest/end", end)
    page.goto(server)
    page.wait_for_selector('h1:has-text("CONTINUUM Transfer guest sandbox")')
    body = page.locator("body").inner_text()
    assert "Synthetic data only. Do not enter real patient information." in body
    assert "You will act in simulated clinical roles. Nothing here reaches a real service." in body
    assert "Sandbox notice from the server." in body and BANNER in body
    _shot(page, "desktop_guest_welcome")
    page.click("#g-staged")
    page.wait_for_selector('h2:has-text("Simulated roles")')
    assert st["starts"] == [True, False]
    page.click('.acct[data-uid="u_referrer"]')
    page.wait_for_selector('.guest-chip:has-text("Guest sandbox, expires in 30 min")')
    assert page.locator("#reset").inner_text() == "Reset my sandbox"
    page.click("#g-end")
    page.wait_for_selector('h1:has-text("CONTINUUM Transfer guest sandbox")')
    assert page.locator("#g-staged").count() == 0
    assert errors == [], errors
    ctx.close()


def test_guest_expiry_rate_limit_and_csrf(browser, server):
    flags = {"expire": False, "limit": False, "csrf": None}
    errors = []
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{"name": "continuum_csrf", "value": "token123", "url": server}])
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/api/guest/status", lambda r: r.fulfill(json={"guest_mode": True, "has_sandbox": True, "notice": "Notice.", "minutes_left": 12}))

    def tasks(route):
        if flags["expire"]:
            return route.fulfill(status=401, json={"error": "guest_sandbox_required", "detail": "Sandbox required"})
        if flags["limit"]:
            flags["limit"] = False
            return route.fulfill(status=429, headers={"Retry-After": "3"}, json={"error": "rate_limited", "detail": "Too many requests"})
        route.continue_()

    def advance(route):
        flags["csrf"] = route.request.headers.get("x-csrf-token")
        route.fulfill(json={"now": "2026-12-05T09:40:00Z"})
    page.route("**/api/cases/*/tasks", tasks)
    page.route("**/api/demo/clock/advance", advance)
    ctx.request.post(server + "/api/login", data={"user_id": "u_referrer"})
    page.goto(server)
    page.wait_for_selector('.guest-chip:has-text("expires in 12 min")')
    page.click("#adv")
    page.wait_for_function("() => true")
    page.wait_for_timeout(300)
    assert flags["csrf"] == "token123"
    flags["limit"] = True
    page.wait_for_selector('#slow:not([hidden])')
    assert "Too many requests, retrying shortly" in page.locator("#slow").inner_text()
    flags["expire"] = True
    page.wait_for_selector('text=Your sandbox expired. Start a new one.', timeout=8000)
    assert errors == [], errors
    ctx.close()
