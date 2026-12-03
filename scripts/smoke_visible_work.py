"""Visible actual execution and evidence through mandatory review; no provider calls."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from playwright.sync_api import sync_playwright, expect
from scripts.smoke_web import ready
from scripts.review_browser import review_prepared


def main(primary=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    expect.set_options(timeout=30000)
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "tests_web.smoke_server",
                "--port",
                "8137",
                "--document-workspace",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(150):
                if ready(8137):
                    break
                if process.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(log.read())
                time.sleep(0.1)
            else:
                raise RuntimeError("Human review browser server did not start")
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
                try:
                    page = browser.new_page(
                        base_url="http://127.0.0.1:8137",
                        viewport={"width": 1920, "height": 1080},
                        locale="en-CA",
                        timezone_id="America/Toronto",
                    )
                    errors = []
                    posts = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on(
                        "request", lambda r: posts.append(r.url) if r.method == "POST" else None
                    )

                    def capture(name):
                        if args.screenshots:
                            args.screenshots.mkdir(parents=True, exist_ok=True)
                            page.screenshot(path=str(args.screenshots / name), full_page=False)

                    def confirm(label, suffix):
                        d = page.get_by_role("dialog", name=label, exact=True)
                        d.get_by_label("Rationale", exact=True).fill(
                            "Simulated browser reviewer confirms this administrative workflow only."
                        )
                        d.get_by_role("checkbox").check()
                        with page.expect_response(
                            lambda r: r.request.method == "POST" and r.url.endswith(suffix),
                            timeout=90000,
                        ) as response:
                            d.get_by_role("button", name="Confirm " + label, exact=True).click()
                        assert response.value.ok, response.value.text()
                        return response.value.json()

                    page.goto("/", wait_until="networkidle")
                    page.get_by_role("button", name="Load Sample Documents", exact=True).click()
                    sid = confirm("Load Sample Documents", "/load")["session_id"]
                    assert page.locator(".we-responsibilities").count() == 0
                    if primary:
                        page.get_by_role("button", name="Process All Work", exact=True).click()
                        prepared = confirm("Process All Work", "/process/auto_all")
                    else:
                        page.get_by_role("button", name="Select All Matching", exact=True).click()
                        page.get_by_role("button", name="AI Powered Close", exact=True).click()
                        prepared = confirm("AI Powered Close", "/selected/close")
                    assert (
                        prepared["prepared_for_review"] == 73
                        and prepared["automatically_closed"] == 0
                    )
                    work = page.get_by_role("dialog", name="Ledgerline at Work", exact=True)
                    expect(work).to_be_visible()
                    expect(
                        work.get_by_role("heading", name="Validation", exact=True)
                    ).to_be_visible()
                    expect(work).to_contain_text("No live AI model request.")
                    expect(page.get_by_test_id("awaiting_review")).to_have_text("73")
                    expect(page.get_by_test_id("reviewed_closed")).to_have_text("0")
                    opid = prepared["operation_id"]
                    prefix = f"/api/document-workspace/sessions/{sid}"
                    recorded = page.request.get(prefix + "/work-executions/" + opid).json()
                    assert recorded["status"] == "completed"
                    assert [len(o["case_ids"]) for o in recorded["outcomes"]] == [73, 73, 29, 0]
                    expect(
                        work.get_by_role("button", name="Previous Step", exact=True)
                    ).to_be_disabled()
                    for stage in recorded["stages"]:
                        expect(
                            work.get_by_role("navigation", name="Execution stages").get_by_role(
                                "button", name=stage["label"], exact=False
                            )
                        ).to_be_visible()
                    capture("01-execution-viewer.png")
                    before = page.request.get(prefix + "/events").json()
                    post_count = len(posts)
                    for index, stage in enumerate(recorded["stages"], 4):
                        panel = work.get_by_role(
                            "region", name=stage["label"] + " execution", exact=True
                        )
                        assert stage["entries"], stage
                        ex = stage["entries"][0]
                        entry = panel.locator(".we-log-entry").first
                        entry.locator("summary").first.click()
                        expect(entry).to_have_attribute("open", "")
                        expect(panel).to_contain_text(ex["item_id"])
                        if stage["id"] == "validation":
                            fields = ex["checked_fields"][0]
                            expect(entry).to_contain_text(fields["document_id"])
                            for value in list(fields["fields"].values())[:5]:
                                expect(entry).to_contain_text(str(value))
                        elif stage["id"] == "reconciliation":
                            for value in ex["comparison"].values():
                                expect(panel).to_contain_text(str(value))
                        elif stage["id"] == "auditing":
                            expect(panel).to_contain_text(ex["issue"])
                        else:
                            assert ex["event_references"]
                            assert all(
                                any(e["id"] == ref["id"] for e in before)
                                for ref in ex["event_references"]
                            )
                        link = panel.get_by_role("link", name="Original PDF", exact=False).first
                        expect(link).to_be_visible()
                        pdf = page.request.get(link.get_attribute("href"))
                        assert pdf.ok and pdf.body().startswith(b"%PDF-")
                        capture(f"{index-2:02}-{stage['id']}-evidence.png")
                        if stage["id"] == "validation":
                            work.get_by_role("button", name="Next Step", exact=True).focus()
                            page.keyboard.press("Enter")
                            expect(
                                work.get_by_role("heading", name="Reconciliation", exact=True)
                            ).to_be_visible()
                            work.get_by_role("button", name="Previous Step", exact=True).click()
                            expect(work.locator(".we-log-entry").first).to_have_attribute(
                                "open", ""
                            )
                        work.get_by_role("button", name="Next Step", exact=True).click()
                    expect(
                        work.get_by_role("heading", name="Work Performed by Ledgerline", exact=True)
                    ).to_be_visible()
                    expect(
                        work.get_by_role("button", name="Next Step", exact=True)
                    ).to_be_disabled()
                    capture("06-final-results.png")
                    assert len(posts) == post_count
                    assert page.request.get(prefix + "/events").json() == before
                    work.get_by_role("button", name="Close work execution", exact=True).click()
                    page.get_by_role(
                        "button", name="Sarah — Management Command Center", exact=True
                    ).click()
                    expect(
                        page.get_by_role(
                            "region", name="Management performance dashboard", exact=True
                        )
                    ).to_be_visible()
                    page.get_by_role("button", name="Maya — Revenue Operations", exact=True).click()
                    expect(work).not_to_be_visible()
                    page.reload(wait_until="networkidle")
                    page.get_by_role("button", name="View Work Completed", exact=True).click()
                    expect(
                        work.get_by_role("heading", name="Validation", exact=True)
                    ).to_be_visible()
                    expect(work.locator(".we-record")).to_contain_text("completed")
                    expect(work.locator(".we-log-entry").first).to_be_visible()
                    capture("08-reopened-execution.png")
                    expect(work.get_by_label("Saved execution", exact=True)).to_have_value(opid)
                    assert (
                        page.request.get(prefix + "/work-executions/" + opid).json()["stages"]
                        == recorded["stages"]
                    )
                    assert page.request.get(prefix + "/events").json() == before
                    # Intrinsic label/select widths must also fit Windows classic gutters.
                    for width in (320, 360, 390, 430):
                        page.set_viewport_size({"width": width, "height": 844})
                        for label in (
                            "Validation",
                            "Reconciliation",
                            "Auditing",
                            "Documentation",
                            "Results",
                        ):
                            work.get_by_role("navigation", name="Execution stages").get_by_role(
                                "button", name=label, exact=False
                            ).click()
                            for container in (
                                work,
                                work.locator(".we-body"),
                                work.locator(".we-sequence"),
                            ):
                                assert container.evaluate(
                                    "el=>el.scrollWidth<=el.clientWidth"
                                ), container.evaluate(
                                    """el=>({
                                    width:el.clientWidth, scroll:el.scrollWidth,
                                    overflow:[...el.querySelectorAll('*')].filter(n=>n.getBoundingClientRect().right>el.getBoundingClientRect().right)
                                      .slice(0,12).map(n=>({tag:n.tagName,cls:n.className,width:n.getBoundingClientRect().width}))
                                })"""
                                )
                    work.get_by_role("navigation", name="Execution stages").get_by_role(
                        "button", name="Validation", exact=False
                    ).click()
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert len(posts) == post_count
                    assert page.request.get(prefix + "/events").json() == before
                    work.locator(".we-log-entry").first.locator("summary").first.click()
                    expect(work.locator(".we-log-entry").first).to_have_attribute("open", "")
                    assert work.evaluate(
                        "el=>el.scrollWidth<=el.clientWidth"
                    ), "Expanded mobile overflow"
                    work.locator(".we-fields").first.scroll_into_view_if_needed()
                    capture("09-mobile-execution.png")
                    page.emulate_media(color_scheme="dark")
                    assert work.evaluate(r"""el => {
                        const rgb = s => s.match(/[\d.]+/g).slice(0,3).map(Number).map(v => {
                            v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
                        });
                        const lum = s => { const c=rgb(s); return .2126*c[0]+.7152*c[1]+.0722*c[2]; };
                        const contrast = (a,b) => (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
                        const heading=el.querySelector('h2'), cell=el.querySelector('tbody th');
                        return contrast(getComputedStyle(heading).color,getComputedStyle(el).backgroundColor)>=4.5
                            && contrast(getComputedStyle(cell).color,getComputedStyle(cell).backgroundColor)>=4.5;
                    }"""), "Dark heading and table labels must meet text contrast"
                    capture("10-dark-execution.png")
                    page.set_viewport_size({"width": 1920, "height": 1080})
                    capture("11-dark-desktop-execution.png")
                    page.emulate_media(color_scheme="light")
                    work.get_by_role("navigation", name="Execution stages").get_by_role(
                        "button", name="Results", exact=False
                    ).click()
                    page.set_viewport_size({"width": 1920, "height": 1080})
                    work.get_by_role("button", name="Continue to Maya’s Review", exact=True).click()
                    expect(work).not_to_be_visible()
                    expect(
                        page.get_by_role("button", name="Awaiting My Review", exact=True)
                    ).to_have_attribute("aria-pressed", "true")
                    expect(
                        page.get_by_role("group", name="Work queue filters", exact=True)
                    ).to_be_in_viewport()
                    capture("07-maya-review-queue.png")
                    page.get_by_role("button", name="Awaiting My Review", exact=True).click()
                    page.locator(".mw-item-link").first.click()
                    detail = page.get_by_role("dialog").filter(
                        has=page.get_by_role(
                            "heading",
                            name="Automated finding · awaiting human verification",
                            exact=True,
                        )
                    )
                    detail.get_by_role("button", name="Review Automated Result", exact=True).click()
                    d = page.get_by_role("dialog", name="Review Automated Result", exact=True)
                    expect(
                        d.get_by_role("button", name="Approve & Close", exact=True)
                    ).to_be_disabled()
                    link = d.get_by_role("link", name="Open review source PDF", exact=False).first
                    expect(link).to_be_visible()
                    pdf = page.request.get(link.get_attribute("href"))
                    assert pdf.ok and pdf.body().startswith(b"%PDF-")
                    d.get_by_label("Review actor attribution", exact=True).fill(
                        "Maya browser fixture reviewer"
                    )
                    d.get_by_label("Review rationale", exact=True).fill(
                        "Individually inspected the displayed source findings, original PDF and deterministic comparison."
                    )
                    d.get_by_role("checkbox").check()
                    with page.expect_response(
                        lambda r: r.request.method == "POST" and r.url.endswith("/human-reviews"),
                        timeout=90000,
                    ) as decision:
                        d.get_by_role("button", name="Approve & Close", exact=True).click()
                    assert decision.value.ok and decision.value.json()["approved"] == 1
                    d.get_by_role("button", name="Done", exact=True).click()
                    page.get_by_role("button", name="Close work item", exact=True).click()
                    expect(page.get_by_test_id("awaiting_review")).to_have_text("72")
                    review_prepared(page, 72)
                    expect(page.get_by_test_id("reviewed_closed")).to_have_text("73")
                    if not primary:
                        page.get_by_role(
                            "button", name="Select All Remaining Work", exact=True
                        ).click()
                        page.get_by_role("button", name="Escalate to Sarah", exact=True).click()
                        handoff = confirm("Escalate Selected to Sarah", "/selected/escalate")
                        assert handoff["handoffs_created"] == 29
                    page.get_by_role(
                        "button", name="Sarah — Management Command Center", exact=True
                    ).click()
                    dashboard = page.get_by_role(
                        "region", name="Management performance dashboard", exact=True
                    )
                    expect(dashboard.get_by_test_id("mp-kpi-identified")).to_contain_text("102")
                    expect(dashboard.get_by_test_id("mp-kpi-reviewed_closed")).to_contain_text("73")
                    expect(dashboard.get_by_test_id("mp-kpi-open")).to_contain_text("29")
                    latest = page.request.get(prefix + "/work-executions/" + opid).json()
                    assert (
                        len(latest["outcomes"][0]["case_ids"]) == 73
                        and not latest["outcomes"][1]["case_ids"]
                    )
                    page.emulate_media(color_scheme="light")
                    page.get_by_role("button", name="Maya — Revenue Operations", exact=True).click()
                    page.get_by_role("button", name="Restart Demo", exact=True).click()
                    new = confirm("Restart Demo", "/restart")
                    assert new["session_id"] != sid
                    expect(page.get_by_test_id("awaiting_review")).to_have_text("0")
                    expect(page.get_by_test_id("reviewed_closed")).to_have_text("0")
                    old = page.request.get(
                        f"/api/document-workspace/sessions/{sid}/activity"
                    ).json()
                    assert (
                        old["metrics"]["closed"]["value"] == 73
                        and old["metrics"]["approved_bulk"]["value"] == 72
                    )
                    assert not any(
                        url.endswith("/management/analyses")
                        or "/billing-reviews" in url
                        or url.endswith("/api/runs")
                        for url in posts
                    ), posts
                    assert not errors, errors
                finally:
                    browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
    print(
        "PASS: actual Validation / Reconciliation / Auditing / Documentation evidence and PDFs; 73 prepared, zero automatic closure, retained progress/reload, keyboard, mobile widths 320–430, light/dark, 1 individual + 72 bulk reviews, 29 unresolved cases and actual Sarah metrics; no paid calls."
    )


if __name__ == "__main__":
    main()
