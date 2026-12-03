"""Actual selected-close execution milestones and evidence, never model inference.

The existing revalidation call parses and reconciles the whole session in one pass.
Its three responsibilities share that real boundary. Documentation completes only
in the same transaction as the committed per-case audit and preparation records.
"""

import json
from uuid import uuid4
from .document_workspace import now
from .store import StoreError

RESPONSIBILITIES = {
    "validation": (
        "Validation",
        "Verify complete and consistent contract, invoice and payment information.",
    ),
    "reconciliation": (
        "Reconciliation",
        "Compare contractual terms, invoices and available payments with deterministic Python rules.",
    ),
    "auditing": (
        "Auditing",
        "Identify discrepancies, missing evidence and unresolved contractual authority.",
    ),
    "documentation": (
        "Documentation",
        "Associate original documents, preserve evidence hashes and record the audit trail.",
    ),
}


def sources(ws, sid, work, metadata):
    return [
        dict(
            document_id=d["document_id"],
            filename=d["filename"],
            file_hash=d["file_hash"],
            document_type=d.get("document_type"),
            pdf_url=f"/api/document-workspace/sessions/{sid}/evidence/{d['file_hash']}",
        )
        for d in metadata
        if d["file_hash"] in work.get("supporting_facts", {})
    ]


def example(ws, sid, work, metadata, **values):
    names = {
        f["fields"].get("Customer name")
        for f in work["supporting_facts"].values()
        if f["fields"].get("Customer name")
    }
    field_doc = next(
        (d for d in metadata if d["document_id"] == values.get("source_document_id")), None
    )
    citations = (
        field_doc.get("evidence", {}).get(values.get("field"), [])
        if field_doc
        else work.get("evidence", [])[:3]
    )
    return dict(
        item_id=work["work_item_id"],
        customer_id=work.get("customer_id"),
        customer_name=next(iter(names)) if len(names) == 1 else work.get("customer_id"),
        category=work["category"],
        sources=sources(ws, sid, work, metadata),
        evidence=citations,
        **values,
    )


class Execution:
    def __init__(self, ws, conn, sid, body, selected=None, kind="selected_close"):
        self.ws, self.conn, self.sid, self.body = ws, conn, sid, body
        self.attempt = uuid4().hex
        self.ids = (
            {s.id for s in body.selected}
            if selected is None
            else {w["work_item_id"] for w in selected}
        )
        self.current = {}
        self.documents = ws.documents(conn)
        with conn:
            self.started = self.emit(
                "work_execution_started",
                selected=(
                    [s.model_dump() for s in body.selected]
                    if selected is None
                    else [dict(id=w["work_item_id"], version=w["version"]) for w in selected]
                ),
                operation_kind=kind,
            )
            self.pass_start = self.emit(
                "work_execution_milestone",
                stage_ids=["validation", "reconciliation", "auditing"],
                status="Running",
                shared_pass=True,
            )
        self.doc_start = None

    def emit(self, kind, **details):
        return self.ws.event(
            self.conn,
            self.sid,
            None,
            kind,
            "deterministic_automation",
            "Ledgerline document engine",
            "Deterministic document validation and reconciliation. No live AI model request.",
            self.body.operation_id,
            details=dict(attempt_id=self.attempt, **details),
        )

    def checked(self, current):
        self.current = {i: w for i, w in current.items() if i in self.ids}
        valid = list(self.current.values())
        docs = {
            d["document_id"] for w in valid for d in sources(self.ws, self.sid, w, self.documents)
        }
        missing = self.ids - self.current.keys()
        comparisons = [w for w in valid if w.get("financial_impact")]
        issues = [w for w in valid if not w["automation_eligible"]]
        field_issues = [
            w
            for w in valid
            if any(f.get("validation_errors") for f in w["supporting_facts"].values())
        ]
        validation = None
        for w in valid:
            for fact in w["supporting_facts"].values():
                if fact.get("validation_errors"):
                    continue
                field = next(
                    (
                        k
                        for k in (
                            "Invoice total",
                            "Subscription amount",
                            "Payment amount",
                            "Document ID",
                        )
                        if fact["fields"].get(k)
                    ),
                    None,
                )
                if field:
                    validation = example(
                        self.ws,
                        self.sid,
                        w,
                        self.documents,
                        field=field,
                        value=fact["fields"][field],
                        source_document_id=fact["document_id"],
                        result="Extracted required field present; no field-validation errors reported for this source.",
                    )
                    break
            if validation:
                break
        recon = next(
            (w for w in comparisons if not w["automation_eligible"]), next(iter(comparisons), None)
        )
        audit = next(
            (
                w
                for w in issues
                if w["category"]
                in ("contract_price_validation", "invoice_reconciliation", "contract_conflict")
            ),
            next(iter(issues), None),
        )
        common = dict(
            started_at=self.pass_start["at"],
            completed_at=now(),
            shared_pass=True,
            source_document_ids=sorted(docs),
        )
        stages = [
            dict(
                common,
                id="validation",
                status="Completed with Exceptions" if missing or field_issues else "Completed",
                case_ids=sorted(self.current),
                completed_checks=len(valid),
                exception_case_ids=sorted(missing | {w["work_item_id"] for w in field_issues}),
                examples=[validation] if validation else [],
            ),
            dict(
                common,
                source_document_ids=sorted(
                    {
                        d["document_id"]
                        for w in comparisons
                        for d in sources(self.ws, self.sid, w, self.documents)
                    }
                ),
                id="reconciliation",
                status=(
                    (
                        "Completed with Exceptions"
                        if any(not w["automation_eligible"] for w in comparisons)
                        else "Completed"
                    )
                    if comparisons
                    else "Not Applicable"
                ),
                case_ids=sorted(w["work_item_id"] for w in comparisons),
                completed_checks=len(comparisons),
                exception_case_ids=sorted(
                    w["work_item_id"] for w in comparisons if not w["automation_eligible"]
                ),
                examples=(
                    [
                        example(
                            self.ws,
                            self.sid,
                            recon,
                            self.documents,
                            comparison=recon["financial_impact"],
                            result=recon["eligibility_reason"],
                        )
                    ]
                    if recon
                    else []
                ),
            ),
            dict(
                common,
                id="auditing",
                status="Completed with Exceptions" if issues or missing else "Completed",
                case_ids=sorted(self.current),
                completed_checks=len(valid),
                exception_case_ids=sorted(missing | {w["work_item_id"] for w in issues}),
                examples=(
                    [
                        example(
                            self.ws,
                            self.sid,
                            audit,
                            self.documents,
                            issue=audit["eligibility_reason"],
                            result="Requires human judgment or additional authority; no correction authorized.",
                        )
                    ]
                    if audit
                    else []
                ),
            ),
        ]
        for stage in stages:
            candidates = (
                valid
                if stage["id"] == "validation"
                else comparisons if stage["id"] == "reconciliation" else issues
            )
            entries = []
            for work in candidates:
                values = dict(result=work["eligibility_reason"])
                if stage["id"] == "validation" or (
                    stage["id"] == "auditing" and not work.get("financial_impact")
                ):
                    values["checked_fields"] = [
                        dict(
                            document_id=f["document_id"],
                            fields=f["fields"],
                            validation_errors=f.get("validation_errors", []),
                            evidence=next(
                                (
                                    d.get("evidence", {})
                                    for d in self.documents
                                    if d["document_id"] == f["document_id"]
                                ),
                                {},
                            ),
                        )
                        for f in work["supporting_facts"].values()
                    ]
                    values["result"] = (
                        "Source fields re-extracted and required-field checks recorded."
                        if work not in field_issues
                        else "Source fields checked; field-validation issues retained for review."
                    )
                elif stage["id"] == "reconciliation":
                    values["comparison"] = work["financial_impact"]
                if stage["id"] == "auditing":
                    values["issue"] = work["eligibility_reason"]
                    values["result"] = work["eligibility_reason"]
                    if work.get("financial_impact"):
                        values["comparison"] = work["financial_impact"]
                entry = example(self.ws, self.sid, work, self.documents, **values)
                entry["status"] = (
                    "Completed with Exceptions"
                    if work["work_item_id"] in stage["exception_case_ids"]
                    else "Completed"
                )
                entries.append(entry)
            # Put the existing representative example first, without copying its facts.
            preferred = stage["examples"][0]["item_id"] if stage["examples"] else None
            stage["entries"] = sorted(entries, key=lambda e: e["item_id"] != preferred)
        with self.conn:
            self.emit(
                "work_execution_milestone",
                stages=stages,
                shared_pass=True,
                scope_note="The engine revalidated the session batch; displayed case results and examples are restricted to the captured selection.",
            )
            self.doc_start = self.emit(
                "work_execution_milestone", stage_ids=["documentation"], status="Running"
            )

    def documented(self, result):
        """Called inside the existing final work transaction; never commit here."""
        processed = (
            self.ids & self.current.keys()
            if "per_item" not in result
            else {
                r["id"]
                for r in result["per_item"]
                if r["outcome"] in ("prepared", "requires_review", "blocked")
                and r["id"] in self.current
            }
        )
        event_rows = [
            json.loads(r[0])
            for r in self.ws.rows(
                self.conn,
                "SELECT body FROM workflow_events WHERE json_extract(body,'$.operation_id')=?",
                (self.body.operation_id,),
            )
        ]
        actual = [
            e
            for e in event_rows
            if e.get("item_id") in processed
            and e["type"]
            in (
                "evidence_validation_recorded",
                "automated_check_prepared",
                "human_review_requested",
                "automatic_disposition_applied",
            )
        ]
        ids = {e["item_id"] for e in actual}
        w = next(
            (
                self.current[i]
                for i in sorted(ids)
                if any(
                    "Invoice total" in f["fields"]
                    for f in self.current[i]["supporting_facts"].values()
                )
                and any(
                    "Contract status" in f["fields"]
                    for f in self.current[i]["supporting_facts"].values()
                )
            ),
            next((self.current[i] for i in sorted(ids)), None),
        )
        ex = (
            example(
                self.ws,
                self.sid,
                w,
                self.documents,
                result="Original source associations and evidence hashes retained with committed audit records.",
                event_references=[
                    dict(id=e["id"], type=e["type"], at=e["at"])
                    for e in actual
                    if e["item_id"] == w["work_item_id"]
                ],
            )
            if w
            else None
        )
        stage = dict(
            id="documentation",
            status=(
                "Completed with Exceptions"
                if result.get("blocked") or result.get("failed")
                else "Completed"
            ),
            started_at=self.doc_start["at"],
            completed_at=now(),
            case_ids=sorted(ids),
            source_document_ids=sorted(
                {
                    d["document_id"]
                    for i in ids
                    for d in sources(self.ws, self.sid, self.current[i], self.documents)
                }
            ),
            completed_checks=len(ids),
            exception_case_ids=sorted(
                r["id"] for r in result.get("per_item", []) if r["outcome"] in ("blocked", "failed")
            ),
            examples=[ex] if ex else [],
            event_ids=[e["id"] for e in actual],
        )
        stage["entries"] = [
            example(
                self.ws,
                self.sid,
                self.current[i],
                self.documents,
                result="Original sources retained with committed work-item audit records; no billing changes authorized.",
                status="Completed",
                event_references=[
                    dict(id=e["id"], type=e["type"], at=e["at"])
                    for e in actual
                    if e["item_id"] == i
                ],
            )
            for i in sorted(ids, key=lambda i: i != (ex["item_id"] if ex else None))
        ]
        self.emit("work_execution_milestone", stages=[stage])

    def failed(self, exc):
        with self.conn:
            self.emit(
                "work_execution_failed",
                error_class=type(exc).__name__,
                message="Execution interrupted or failed safely. Inspect committed records; no uncommitted success is claimed.",
            )


def read_execution(ws, sid, oid=None):
    with ws.database(ws.directory(sid) / "journal.sqlite3") as conn:
        ws.execute(conn, "BEGIN")
        operations = ws.rows(
            conn, "SELECT id,status,result FROM workflow_operations ORDER BY rowid DESC"
        )
        events = [
            json.loads(r[0])
            for r in ws.rows(
                conn,
                "SELECT body FROM workflow_events WHERE json_extract(body,'$.type') LIKE 'work_execution_%' ORDER BY sequence",
            )
        ]
        works = {w["work_item_id"]: w for w in ws.works(conn)}
        preparation_events = [
            json.loads(r[0])
            for r in ws.rows(
                conn,
                "SELECT body FROM workflow_events WHERE json_extract(body,'$.type')='automated_check_prepared'",
            )
        ]
    listed = [
        dict(
            id=o["id"],
            status=o["status"],
            at=next(
                e["at"]
                for e in reversed(events)
                if e["operation_id"] == o["id"] and e["type"] == "work_execution_started"
            ),
        )
        for o in operations
        if any(
            e["operation_id"] == o["id"] and e["type"] == "work_execution_started" for e in events
        )
    ]
    if oid is None:
        return dict(session_id=sid, operations=listed)
    op = next((o for o in operations if o["id"] == oid), None)
    if not op:
        raise StoreError(404, "Unknown operation in this session")
    history = [e for e in events if e["operation_id"] == oid]
    start = next((e for e in reversed(history) if e["type"] == "work_execution_started"), None)
    attempt = start["details"]["attempt_id"] if start else None
    active_events = (
        [e for e in history if e["details"].get("attempt_id") == attempt] if start else []
    )
    stages = {
        i: dict(
            id=i,
            label=label,
            description=description,
            status="Not Started" if start else "Not Applicable",
            started_at=None,
            completed_at=None,
            case_ids=[],
            source_document_ids=[],
            completed_checks=None,
            exception_case_ids=[],
            examples=[],
            event_ids=[],
        )
        for i, (label, description) in RESPONSIBILITIES.items()
    }
    for e in active_events:
        d = e["details"]
        for i in d.get("stage_ids", []):
            stages[i].update(status=d["status"], started_at=e["at"], event_ids=[e["id"]])
        for stage in d.get("stages", []):
            stages[stage["id"]].update(
                stage, event_ids=sorted(set(stage.get("event_ids", []) + [e["id"]]))
            )
    if op["status"] != "running":
        for s in stages.values():
            if s["status"] == "Running":
                s.update(
                    status="Failed",
                    failure="No completion milestone was committed before interruption.",
                )
    result = json.loads(op["result"]) if op["result"] else {}
    per_item = result.get("per_item", []) if op["status"] == "completed" else []
    prepared = sorted(r["id"] for r in per_item if r["outcome"] == "prepared")
    selected_ids = [s["id"] for s in start["details"]["selected"]] if start else []
    if (
        start
        and start["details"].get("operation_kind", "selected_close") != "selected_close"
        and op["status"] == "completed"
    ):
        # Read the actual committed preparation events, never infer success from eligibility.
        prepared = sorted({e["item_id"] for e in preparation_events if e["operation_id"] == oid})
        per_item = [dict(id=i, outcome="recorded") for i in selected_ids]
    pending = sorted(
        i
        for i in {r["id"] for r in per_item}
        if i in works and works[i]["status"] == "Awaiting Maya Review"
    )
    exceptions = sorted(
        {i for s in stages.values() if s["id"] == "auditing" for i in s["exception_case_ids"]}
        | {r["id"] for r in per_item if r["outcome"] == "requires_review"}
    )
    failed = sorted(r["id"] for r in per_item if r["outcome"] in ("failed", "blocked"))
    return dict(
        session_id=sid,
        operation_id=oid,
        automatically_closed=(
            result.get("automatically_closed") if op["status"] == "completed" else None
        ),
        instrumented=bool(start),
        attempt_id=attempt,
        status=op["status"],
        stages=list(stages.values()),
        events=history,
        outcomes=[
            dict(id="prepared", label="Automated checks prepared", case_ids=prepared),
            dict(id="pending", label="Awaiting Maya Review now", case_ids=pending),
            dict(
                id="exceptions", label="Exceptions requiring human attention", case_ids=exceptions
            ),
            dict(id="blocked", label="Failed or blocked cases", case_ids=failed),
        ],
        selected_ids=selected_ids,
        operation_kind=start["details"].get("operation_kind", "selected_close") if start else None,
        current_cases=[
            dict(id=w["work_item_id"], customer_id=w["customer_id"], status=w["status"])
            for w in works.values()
        ],
        recorded_only=op["status"] != "running",
        provenance="Deterministic document validation and reconciliation. No live AI model request.",
        scope_note="Validation, Reconciliation and Auditing share one measured revalidation pass, not independent sequential execution. Recorded examples retain values at execution time; original PDF integrity is checked when opened. Documentation completion and prepared work are committed atomically.",
        read_only=sid != ws.active(),
    )
