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


def main():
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
                    responsibilities = page.get_by_role(
                        "region", name="Maya’s Responsibilities", exact=True
                    )
                    for name in ("Validation", "Reconciliation", "Auditing", "Documentation"):
                        expect(
                            responsibilities.get_by_role("heading", name=name, exact=True)
                        ).to_be_visible()
                    capture("01-maya-responsibilities.png")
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
                        work.get_by_role("heading", name="Work Performed by Ledgerline", exact=True)
                    ).to_be_visible()
                    expect(work).to_contain_text("No live AI model request.")
                    expect(page.get_by_test_id("awaiting_review")).to_have_text("73")
                    expect(page.get_by_test_id("reviewed_closed")).to_have_text("0")
                    opid = prepared["operation_id"]
                    prefix = f"/api/document-workspace/sessions/{sid}"
                    recorded = page.request.get(prefix + "/work-executions/" + opid).json()
                    assert recorded["status"] == "completed"
                    assert [len(o["case_ids"]) for o in recorded["outcomes"]] == [73, 73, 29, 0]
                    for stage in recorded["stages"]:
                        expect(
                            work.get_by_role(
                                "article", name=stage["label"] + " execution", exact=True
                            )
                        ).to_be_visible()
                    capture("02-ledgerline-at-work.png")
                    capture("03-work-performed.png")
                    before = page.request.get(prefix + "/events").json()
                    post_count = len(posts)
                    for index, stage in enumerate(recorded["stages"], 4):
                        panel = work.get_by_role(
                            "article", name=stage["label"] + " execution", exact=True
                        )
                        panel.get_by_text("See What Ledgerline Did", exact=True).click()
                        assert stage["examples"], stage
                        ex = stage["examples"][0]
                        expect(panel).to_contain_text(ex["item_id"])
                        if stage["id"] == "validation":
                            expect(panel).to_contain_text(ex["value"])
                            expect(panel).to_contain_text(ex["source_document_id"])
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
                        if args.screenshots:
                            panel.screenshot(
                                path=str(args.screenshots / f"{index:02}-{stage['id']}-example.png")
                            )
                        panel.get_by_text("See What Ledgerline Did", exact=True).click()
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
                    page.get_by_role("button", name="View Work Performed", exact=True).click()
                    expect(
                        work.get_by_role("heading", name="Work Performed by Ledgerline", exact=True)
                    ).to_be_visible()
                    expect(work.get_by_label("Saved execution", exact=True)).to_have_value(opid)
                    assert (
                        page.request.get(prefix + "/work-executions/" + opid).json()["stages"]
                        == recorded["stages"]
                    )
                    assert page.request.get(prefix + "/events").json() == before
                    page.set_viewport_size({"width": 390, "height": 844})
                    expect(work).to_be_visible()
                    assert work.evaluate(
                        "el=>el.scrollWidth<=el.clientWidth"
                    ), "Mobile execution overflow"
                    capture("09-mobile-execution.png")
                    page.set_viewport_size({"width": 1920, "height": 1080})
                    work.get_by_role("button", name="Continue to Maya’s Review", exact=True).click()
                    expect(work).not_to_be_visible()
                    expect(
                        page.get_by_role("button", name="Awaiting My Review", exact=True)
                    ).to_have_attribute("aria-pressed", "true")
                    expect(
                        page.get_by_role("group", name="Work queue filters", exact=True)
                    ).to_be_in_viewport()
                    capture("08-maya-review-queue.png")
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
                    capture("02-individual-evidence-review.png")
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
                    capture("03-bulk-attested-review.png")
                    page.get_by_role("button", name="Select All Remaining Work", exact=True).click()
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
        "PASS: actual Validation / Reconciliation / Auditing / Documentation evidence and PDFs; 73 prepared, zero automatic closure, retained progress/reload, mobile, 1 individual + 72 bulk reviews, 29 Sarah handoffs and no paid calls."
    )


if __name__ == "__main__":
    main()
