# Ledgerline 2.0 Stage 3.5 — Guided execution replay and evidence log

**Ledgerline at Work** is now a full-width, presenter-controlled execution viewer.
Validation → Reconciliation → Auditing → Documentation → Results form a navigable
sequence. Expand a recorded case entry to inspect its extracted values, financial
comparison, unresolved issue or committed audit records, beside original PDF links.
Replay reads saved evidence. It never repeats processing or launches an OpenAI request.

## Windows Git Bash update and launch

Stop the existing Ledgerline server with **Ctrl+C** in its launcher console. Preserve
`.web-venv`, `agent-runtime-web`, `runs/web`, `runs/web-documents`, original PDFs,
SQLite journals and all retained history.

```bash
git fetch origin
git switch feature/ledgerline2-guided-execution-replay
git pull --ff-only
source .web-venv/Scripts/activate
python -m pip install -r requirements-web.txt -r requirements-documents.txt
npm ci --prefix frontend
npm --prefix frontend run build
python -m contract_to_cash.web
```

Alternatively, after rebuilding, double-click **Start Ledgerline.cmd** or its desktop
shortcut. Open `http://127.0.0.1:8000/`. Python 3.13 and Node 22.12+ are required;
first-time installation is described in [Stage 2 setup](LEDGERLINE2_STAGE2.md).
On Linux/macOS activate `.web-venv/bin/activate` instead. Restart after an update to
load new Python code; a browser refresh alone does not update a running backend.

## Presenter walkthrough

Use 1920 × 1080 at 100% zoom. The static responsibility banner has been removed;
Maya’s main workspace focuses on incoming work, review and unresolved exceptions.

1. **Load Sample Documents**. Confirm the fictional source intake. The unchanged
   sample contains 149 PDFs and 102 work items. Existing sessions are retained.
2. Use **Process All Work**, the primary action when no subset is selected. Enter
   attribution and rationale and confirm the administrative-only scope.
3. **Ledgerline at Work** opens as the real request begins. Fast work appears completed
   immediately; there is no artificial sequence or delay. Validation is the initial stage.
   The banner explicitly identifies deterministic processing, with no live model request.
4. Expand the first Validation log entry. Show the actual customer and source IDs,
   extracted financial/contract fields, field-validation result and original PDF links.
   **All extracted fields** exposes the remaining values. Use **Open supporting work
   item** for the existing case inspector; **View Work Completed** returns to the viewer.
5. Use **Next Step** to Reconciliation. Expand a comparison. The table shows the actual
   saved currency, contract-based expected amount, invoiced amount and difference.
   Python calculates the values; the frontend does not perform financial arithmetic.
6. Use **Next Step** to Auditing. Expand an exception. Financial exceptions include
   their saved comparison; other issues expose their source fields. Uncertainty,
   missing authority and unresolved discrepancies remain visible. No correction is implied.
7. Use **Next Step** to Documentation. Expand a case to inspect actual committed
   evidence-validation, preparation or disposition audit events and original source PDFs.
   **Evidence & provenance references** contains source hashes, citations, milestone
   IDs, operation ID and attempt ID. Stage references include the actual recorded times.
8. Use **Previous Step** to revisit evidence. Expanded entries remain open across stage
   changes and closing/reopening within the mounted workspace. Stage buttons also permit
   direct navigation. Nothing auto-advances after completion. Keyboard users can Tab to
   the stage buttons, disclosure summaries and navigation controls, then use Enter/Space.
9. Advance to **Results**. On the unchanged sample, actual persisted outcomes show
   73 checks prepared, 73 currently awaiting Maya, 29 unresolved exceptions and **zero
   automatically closed**. Click an outcome to inspect its contributing cases. Unknown or
   unrecorded quantities are not invented.
10. **Continue to Maya’s Review** opens the actual Awaiting My Review queue. Inspect and
    individually approve one result. Use **Review All** to explicitly bulk-attest the remaining
    eligible 72. Review actor, rationale, evidence/version checks, acknowledgement and audit
    history remain mandatory. Rejection and escalation retain their existing workflows.
11. Open Sarah’s Management Command Center. Her metrics reflect actual persisted
    preparation, review, closure and exception-routing events. Replay navigation does not
    add management contributions or change case state.
12. Return to Maya and select **View Work Completed**. Choose the saved execution if
    needed. Refresh and reopen it again: the same operation, evidence and audit records
    remain available without reprocessing. Historical preparation remains 73 after review;
    the **Awaiting Maya Review now** count correctly falls to zero after all 73 approvals.

Six case entries are shown per log page. Search by customer, case ID or issue text, and
use **Next entries** / **Previous entries** to inspect the rest. The viewer has one main
scroll region with fixed stage navigation and Previous/Next controls. Mobile adapts to
one evidence column. Light and dark mode follow the operating system/browser preference.

## Processing commands and recorded scope

| Command | Existing semantics | Guided viewer |
| --- | --- | --- |
| Process All Work / Auto Complete All | Revalidate the batch, prepare eligible administrative checks, route supported exceptions; no automatic closure | Real shared pass, committed documentation and actual outcomes |
| AI Powered Close (selected work) | Check captured item versions, prepare permitted selected work, retain unresolved selected exceptions | Same viewer, restricted to the captured selection |
| Process Routine Work | Prepare eligible routine administrative checks; preserve other dispositions and safeguards | Same viewer; documentation includes only cases with actual committed records |
| Individual review, rejection, escalation or financial referral | Existing explicit human decision with its own authority and provenance | Existing review/case interface; no invented four-stage replay |

The selected action keeps its established name, but is explicitly labeled deterministic.
Bulk commands keep their existing routing differences; presentation does not make them
interchangeable or authorize financial changes. Instrumentation also supports the existing
bulk `auto` API mode. Both primary bulk paths open the same guided viewer and retain it
after completion. Review controls are disabled in retained read-only sessions.

## Accuracy, persistence and recovery

- Validation, Reconciliation and Auditing share the engine’s **one actual revalidation
  pass**. Case entries are evidence results within that shared operation, not independent
  tool calls or timed subtasks. The first representative case is surfaced for presentation;
  case order within a shared pass does not assert an independent execution chronology.
- Case entries store real extracted source values, errors, field citations, deterministic
  comparison objects and eligibility reasons in the existing append-only milestone journal.
  Documentation entries reference actual work-item events, committed atomically with the
  prepared work. No financial engine or fixture files were rewritten.
- Stage 3.4 executions remain inspectable through their original representative examples,
  with an explicit message that a full case log was not recorded. Older uninstrumented
  operations are never reconstructed as successful four-stage executions.
- Polling uses the existing read-only status endpoint. Stage changes, source inspection,
  search, pagination, reopening and refresh issue no processing POSTs. Retrying a failed
  operation requires deliberate original confirmation and preserves the same operation ID;
  attempts remain distinct in history.
- Failed/interrupted transactions cannot claim committed documentation or preparation.
  Completed revalidation evidence can remain available after a later failure. An active
  operation can be reopened after refresh; completed history stays navigable afterwards.
- If no qualifying comparison or exception exists in the captured scope, the viewer says
  so. Failed/blocked references do not grant access to another session. Original PDFs are
  checked by the existing integrity endpoint when opened; changed sources are rejected.
- Localhost binding, session isolation, CSRF/Origin checks, source integrity, immutable
  history, pricing/paid-launch gates and explicit human financial authority remain intact.
  API credentials stay server-side. Passwordless localhost mode is unsuitable for public
  deployment; proper authentication/authorization is required before network hosting.

## Validation and screenshot evidence

Tests use fictional documents and simulated SDK/reviewer interactions, never paid API calls.
The Windows/Ubuntu CI matrix runs all five Python suites with ResourceWarning as an error,
frontend tests/build, schema snapshot check, alternate-seed evaluation and all fifteen
browser workflows. New tests cover all bulk entry points, exact case-level facts and
committed audit references, idempotent repeats and interrupted rollback/retry. Browser
coverage exercises both selected processing and primary Process All Work, every expanded
stage, original PDF bytes, keyboard navigation, preserved expansion, reload/reopening,
light/dark and mobile layouts (320, 360, 390 and 430 pixels), one individual approval + 72 bulk approvals and Sarah’s
actual 102/73/29 workflow counts. Navigation is checked against unchanged POST and journal
counts. Existing browser assertions and human review steps remain enabled.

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
python -m scripts.smoke_execution_replay --screenshots docs/screenshots/stage35
```

Screenshots show actual fictional source evidence and explicitly simulated browser review
interactions, not genuine employee decisions or model inference. Captures were visually
inspected for stage clarity, readable evidence, fixed navigation, overflow and theme contrast:

- [Execution viewer after processing](screenshots/stage35/01-execution-viewer.png)
- [Validation — source fields](screenshots/stage35/02-validation-evidence.png)
- [Reconciliation — actual calculation](screenshots/stage35/03-reconciliation-evidence.png)
- [Auditing — actual exception](screenshots/stage35/04-auditing-evidence.png)
- [Documentation — sources and audit events](screenshots/stage35/05-documentation-evidence.png)
- [Final results](screenshots/stage35/06-final-results.png)
- [Maya’s review queue](screenshots/stage35/07-maya-review-queue.png)
- [Reopened saved execution](screenshots/stage35/08-reopened-execution.png)
- [Mobile evidence](screenshots/stage35/09-mobile-execution.png)
- [Dark mobile evidence](screenshots/stage35/10-dark-execution.png)
- [Dark desktop evidence](screenshots/stage35/11-dark-desktop-execution.png)

The initial Windows CI run exposed intrinsic sizing in the saved-execution selector and
stage grid that overflowed at mobile width. Both controls now shrink to available space
without hiding content. The regression checks the dialog, stage navigation and scroll
region at 320, 360, 390 and 430 pixels; the original overflow assertion remains strict.
