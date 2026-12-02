# Ledgerline 2.0 Stage 3.4 — Make the Automation Work Visible

Maya’s workspace now introduces **Validation**, **Reconciliation**, **Auditing** and
**Documentation** before work preparation. **Ledgerline at Work** shows actual
execution milestones and source-backed examples. **Work Performed by Ledgerline**
then leads to Maya’s existing review queue. No live model request is involved.

## Windows update and launch — Git Bash

Stop the server with **Ctrl+C** in its launcher/server console before updating.
Keep `.web-venv`, `agent-runtime-web`, `runs/web`, `runs/web-documents`, original PDFs,
SQLite journals and retained sessions. Do not delete or regenerate history or fixtures.

```bash
git fetch origin
git switch feature/ledgerline2-visible-work-execution
git pull --ff-only
source .web-venv/Scripts/activate
python -m pip install -r requirements-web.txt -r requirements-documents.txt
npm ci --prefix frontend
npm --prefix frontend run build
python -m contract_to_cash.web
```

After rebuilding, you can instead double-click **Start Ledgerline.cmd** or its shortcut.
Open `http://127.0.0.1:8000/`. Python 3.13 and Node 22.12+ are required. First-time
installation remains in [Stage 2 setup](LEDGERLINE2_STAGE2.md). Linux/macOS use
`.web-venv/bin/activate`. Restart after updates; an old process retains old Python code.

The application remains strictly bound to **127.0.0.1**. Passwordless local mode is
unsuitable for public or network deployment. Proper authentication and authorization
are required before any future hosted deployment. Persona selection and typed reviewer
attribution are not authenticated role-based access control. API credentials remain
server-side; none are needed to demonstrate this deterministic workflow.

## Twenty-minute presenter walkthrough

Use a 1920 × 1080 desktop at 100% zoom. The recorded execution overview keeps all four
responsibility headings, the four outcome metrics and the review transition together.
Expanded examples can scroll; mobile adapts to one column. Fast work is shown as
completed immediately, with no artificial delays or replay pretending to be live.

### 0–3 minutes: the responsibilities and the source

1. **Load Sample Documents**, confirming the isolated intake. On the unchanged sample,
   149 original fictional PDFs produce 102 persisted work items. They are not closed.
2. Show **Maya’s Responsibilities**. Use the four exact headings to describe what a
   Billing Analyst and Contract Administrator would traditionally examine manually.
3. Open an existing work item or **Show Me the Work** if you want a manual-work example.
   Source PDFs and the original walkthrough remain available.

### 3–10 minutes: show the repetitive groundwork

4. Choose **All Work → Select All Matching → AI Powered Close**, then confirm the
   administrative-only operation with attribution, rationale and acknowledgement.
   Selecting all 102 is useful for filming because it includes genuine exception examples.
5. **Ledgerline at Work** opens as the actual request starts. It reads backend records.
   You may see Running, or immediate completed results if processing finishes quickly.
   Read the caption: **Deterministic document validation and reconciliation. No live AI
   model request.** The paid advisor is a different, separately authorized workflow.
6. Explain that Validation, Reconciliation and Auditing share one real revalidation pass;
   the interface does not pretend they are three independently timed sequential jobs.
   Documentation completes with the committed audit/preparation transaction.
7. Under **Validation**, expand **See What Ledgerline Did**. Show the actual customer,
   extracted field, value and source-document reference. Open the original PDF. The
   evidence details cite the corresponding field in that original document.
8. Under **Reconciliation**, show the actual deterministic comparison. Read the currency,
   contract-based expected total, invoiced total and calculated difference as displayed.
   Figures come directly from the existing Python rules; the browser does no arithmetic.
9. Under **Auditing**, show the recorded discrepancy or authority/evidence issue and its
   original documents. A discrepancy is identification, not a corrected invoice.
10. Under **Documentation**, show a real work item’s source bundle, original PDFs,
    evidence hashes and actual audit-event references. These are retained associations,
    not documents fabricated by an AI model.

If you select only eligible checks, a genuine auditing exception might not exist in
that scope. The UI explicitly says that no qualifying issue example was recorded;
it never borrows a more interesting case from outside the selection or invents one.

### 10–15 minutes: preserve Maya’s accountability

11. **Work Performed by Ledgerline** shows operation-backed outcomes. In the unchanged
    full sample: 73 checks prepared, 73 awaiting Maya’s review, 29 exceptions requiring
    human attention and no automatic closure. These are fixture expectations, not constants.
12. Click each outcome or stage-count button to inspect its exact contributing case set.
    Search/page through the references and open the existing work-item inspector.
13. **Continue to Maya’s Review** opens **Awaiting My Review** and clears unrelated search
    text. Prepared checks are still open. Individually inspect and approve one result;
    **Review All** explicitly bulk-attests the remaining 72 with existing provenance.
    Reject, request evidence and escalate remain available under their existing rules.
14. The final administrative closure count is 73 only after explicit human approval.
    Outstanding exceptions remain unresolved. No invoice, credit, cash or contractual
    authority has been changed by preparation or review.

### 15–20 minutes: management handoff and questions

15. Explicitly select the remaining exceptions and **Escalate to Sarah**. On the unchanged
    full scenario, 29 actual handoffs enter management oversight.
16. Switch to Sarah. Her Stage 3.3 dashboard shows the same persisted work and review
    events: 102 identified, 73 reviewed/closed and 29 open, with real decision ownership.
    Current distribution and function contributions retain their separate counting rules.
17. Return to Maya and use **View Work Performed** or **Saved execution** to reopen the
    original operation. Refreshing/reopening reads retained records; it never resubmits
    work, produces approvals or triggers a paid request.

Before filming another run, use the existing archive-preserving **Restart Demo** flow
from Maya. Older sessions and their PDFs, decisions and execution records remain
readable. This feature never silently resets an incomplete investigation.

## Truthful progress, scope and recovery

The selected-close command still uses the existing deterministic `revalidate` call,
per-item savepoints and final atomic work/audit transaction. The financial parser and
calculation engine are unchanged. No new worker service or database migration is needed.

New append-only events in `workflow_events` record actual execution starts, shared-pass
milestones, documentation completion and safe failures. Each attempt has its own ID;
retries preserve prior events and never merge an interrupted attempt into a completed one.

- The engine revalidates the session PDF batch. Displayed case results and examples are
  limited to the captured selection. Numeric reconciliation sets contain only cases
  with an actual recorded financial comparison; source-document IDs match those cases.
- Validation counts case checks, not arbitrary numbers of individual fields. Field errors
  and missing/changed-source cases remain exceptions. A clean example is not a claim
  that every source passed validation.
- Auditing classifies actual fresh eligibility/authority exceptions. Its cases overlap
  validation/reconciliation; do not add the four responsibility counts as independent work.
- Documentation completion is committed in the same transaction as the preparation and
  per-case audit records. A rollback cannot publish a successful documentation milestone
  or prepared count. Partial item failures exclude uncommitted work from its case set.
- Recorded examples retain values and source references at execution time. Original PDF
  links use the existing integrity-checked endpoint; missing or changed PDFs are blocked.
  Reopening does not substitute new figures or fabricate historical approvals.
- **Automated checks prepared** is the historical operation outcome; **Awaiting Maya Review
  now** uses current persisted status for those selected cases. After approval, the first
  remains 73 while the latter becomes zero. These measures are intentionally different.
- Exceptions and failed/blocked attempts are separate outcome sets and can overlap.
  Unknown/foreign attempted references do not expose another session’s work or documents.
- A completed engine pass may have genuinely finished before a later documentation
  transaction failed. That pass remains recorded as completed; documentation lacks a
  completion record and is Failed after interruption. No uncommitted success is claimed.
- On restart the existing initializer marks running operations interrupted. Any stage
  lacking a completion milestone is shown Failed, or Not Started when it never began.
  It does not invent completion times or stage events.
- Historical operations without instrumentation are explicitly Not Applicable/unavailable
  for stage reconstruction. Existing work and human-review history are not rewritten.

The UI reads real state changes and stops polling on completion. If the browser did not
confirm a POST response, inspect saved records first. While the original confirmation
is available, **Retry original confirmation** reuses its operation ID and existing
idempotency protections; it does not automatically post. After a reload, no mutation is
replayed. An interrupted run can be inspected and a new administrative request explicitly
confirmed; existing versions/review safeguards prevent duplicate preparation or closure.
The processing view can be closed without pretending to cancel the server’s work.

## Read-only APIs and safeguards

- `GET /api/document-workspace/sessions/{sid}/work-executions` lists instrumented executions.
- `GET /api/document-workspace/sessions/{sid}/work-executions/{operation_id}` returns the
  operation/attempt state, four categories, immutable milestones, examples, source IDs,
  exact case sets and current review status. Unknown operations in another session are 404.

Both use the existing reader/Origin/localhost boundary. Mutations keep the same CSRF,
explicit confirmation, selection versions, source checks, session isolation and paid-run
restrictions. Read connections and cursors close explicitly, including on Windows.
Safe failure details contain error classes and generic recovery guidance, not exception
messages, request payloads, API keys or stack traces. No LLM reasoning, provider IDs,
token usage, API costs or tool calls are invented by execution instrumentation.

The original single-item and Process All Work entry points retain their existing
functionality; this new execution view instruments **AI Powered Close** (selected close).
Sarah’s advisor, financial safeguards, corrective actions and history retain their existing
behavior. New observation events do not count as extra human reviews, closures or
management handoffs in Sarah’s projections. The legacy live coverage display also now
uses successful persisted retrieval/comparison results before the final report exists,
rather than showing zero throughout processing. Repeated results count once; requested
or failed calls do not count. The published report remains authoritative for final coverage,
financial totals and screening completion.

## Automated verification and screenshots

The Windows/Ubuntu matrix runs all Python suites, frontend tests/builds, schema checks,
alternate-seed evaluation and all fourteen browser workflows. Earlier browser flows
now explicitly dismiss the real execution summary before continuing; their assertions
and review requirements remain enabled.

New backend/API tests verify real stage attribution and shared timestamps, exact source
and citation references, engine comparison equality, audit validity, documentation event
references, read-only observation during an actual held test pass, fast completion,
partial failures, rollback/retry attempts, restart recovery, immutable events, old-session
compatibility, source tampering, human approval boundaries and safe error diagnostics.
Providers are mocked; tests do not make paid OpenAI requests.

```bash
python -W error::ResourceWarning -m unittest discover -s contract_to_cash/tests -v
python -W error::ResourceWarning -m unittest discover -s tests_web -v
python -W error::ResourceWarning -m unittest discover -s tests_launcher -v
python -W error::ResourceWarning -m unittest discover -s tests_documents -v
python -W error::ResourceWarning -m unittest discover -s tests_workspace -v
python -m scripts.export_web_schema --check
npm --prefix frontend run build
npm --prefix frontend test
python -m playwright install chromium --only-shell
python -m scripts.smoke_visible_work --screenshots docs/screenshots/stage34
```

The browser flow uses actual PDF processing and explicitly simulated human interactions,
not live model execution or genuine employee approvals. Screenshots were generated and
visually inspected for readable four-category framing, source examples, minimal scrolling
and desktop/mobile behavior:

- [Maya’s Responsibilities](screenshots/stage34/01-maya-responsibilities.png)
- [Ledgerline at Work — truthful fast completion](screenshots/stage34/02-ledgerline-at-work.png)
- [Work Performed summary](screenshots/stage34/03-work-performed.png)
- [Validation example](screenshots/stage34/04-validation-example.png)
- [Reconciliation example](screenshots/stage34/05-reconciliation-example.png)
- [Auditing example](screenshots/stage34/06-auditing-example.png)
- [Documentation example](screenshots/stage34/07-documentation-example.png)
- [Continue to Maya’s review queue](screenshots/stage34/08-maya-review-queue.png)
- [Mobile execution](screenshots/stage34/09-mobile-execution.png)
