"""Real execution milestones and retained evidence; providers are never invoked."""

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from contract_to_cash.web.document_workspace import DocumentWorkspace, encoded
from contract_to_cash.web.store import Store, Settings, StoreError
from contract_to_cash.web.selected_workflow import SelectedCommand, selected_operation
from contract_to_cash.web.work_execution import Execution, read_execution
from tests_workspace.test_workspace import command
from tests_workspace.test_human_review_activity import approve_pending


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Settings(root=Path(self.tmp.name) / "runs"))
        self.addCleanup(self.store.close)
        self.ws = DocumentWorkspace(self.store)
        self.snap = self.ws.load()
        self.sid = self.snap["session_id"]

    def events(self):
        with self.ws.database(self.ws.directory(self.sid) / "journal.sqlite3") as conn:
            return [
                json.loads(r[0])
                for r in self.ws.rows(conn, "SELECT body FROM workflow_events ORDER BY sequence")
            ]

    def body(self, items=None):
        return SelectedCommand(
            **command(expected_session=self.sid).model_dump(),
            selected=[
                dict(id=w["work_item_id"], version=w["version"])
                for w in (self.snap["items"] if items is None else items)
            ]
        )

    def run_close(self, body=None):
        body = body or self.body()
        with patch("socket.create_connection", side_effect=AssertionError("No provider calls")):
            result = selected_operation(self.ws, self.sid, "close", body)
        return result, read_execution(self.ws, self.sid, body.operation_id)

    def test_bulk_entry_points_record_their_own_real_work(self):
        for mode in ("auto_all", "routine", "auto"):
            with self.subTest(mode=mode):
                if mode != "auto_all":
                    self.snap = self.ws.load(
                        restart=True,
                        expected_session=self.sid,
                        command=command(expected_session=self.sid),
                    )
                    self.sid = self.snap["session_id"]
                body = command(expected_session=self.sid)
                with patch(
                    "socket.create_connection", side_effect=AssertionError("No provider calls")
                ):
                    result = self.ws.perform(self.sid, mode, body)
                data = read_execution(self.ws, self.sid, body.operation_id)
                self.assertEqual(data["operation_kind"], mode)
                self.assertEqual(result["prepared_for_review"], 73)
                self.assertEqual(result["automatically_closed"], 0)
                self.assertEqual([len(o["case_ids"]) for o in data["outcomes"]], [73, 73, 29, 0])
                self.assertEqual(
                    len(data["stages"][3]["entries"]), 73 if mode == "routine" else 102
                )
                before = self.events()
                self.assertEqual(self.ws.perform(self.sid, mode, body), result)
                self.assertEqual(self.events(), before)

    def test_case_log_entries_retain_actual_values_and_committed_audits(self):
        _, data = self.run_close()
        fresh = self.ws.revalidate(self.sid)
        events = {e["id"]: e for e in self.events()}
        for stage in data["stages"]:
            self.assertEqual(len({e["item_id"] for e in stage["entries"]}), len(stage["entries"]))
            for entry in stage["entries"]:
                work = fresh[entry["item_id"]]
                self.assertTrue(entry["sources"])
                self.assertIn(entry["item_id"], stage["case_ids"])
                if stage["id"] == "validation":
                    self.assertEqual(
                        [d["fields"] for d in entry["checked_fields"]],
                        [f["fields"] for f in work["supporting_facts"].values()],
                    )
                if stage["id"] == "reconciliation":
                    self.assertEqual(entry["comparison"], work["financial_impact"])
                if stage["id"] == "auditing":
                    self.assertFalse(work["automation_eligible"])
                    self.assertEqual(entry["issue"], work["eligibility_reason"])
                if stage["id"] == "documentation":
                    self.assertTrue(entry["event_references"])
                    for ref in entry["event_references"]:
                        self.assertEqual(events[ref["id"]]["item_id"], entry["item_id"])
                        self.assertEqual(events[ref["id"]]["operation_id"], data["operation_id"])

    def test_bulk_interruption_never_claims_documentation_or_preparation(self):
        body = command(expected_session=self.sid)
        with patch.object(Execution, "documented", side_effect=RuntimeError("private detail")):
            with self.assertRaises(RuntimeError):
                self.ws.perform(self.sid, "auto_all", body)
        data = read_execution(self.ws, self.sid, body.operation_id)
        self.assertEqual(data["status"], "interrupted")
        self.assertEqual(data["stages"][3]["status"], "Failed")
        self.assertEqual(data["outcomes"][0]["case_ids"], [])
        self.assertNotIn("private detail", json.dumps(data))
        self.assertFalse(
            any(w["status"] == "Awaiting Maya Review" for w in self.ws.snapshot()["items"])
        )
        self.ws.perform(self.sid, "auto_all", body)
        retried = read_execution(self.ws, self.sid, body.operation_id)
        self.assertNotEqual(data["attempt_id"], retried["attempt_id"])
        self.assertEqual(len(retried["outcomes"][0]["case_ids"]), 73)

    def test_real_four_responsibilities_share_actual_pass_and_commit(self):
        result, data = self.run_close()
        self.assertEqual(result["prepared_for_review"], 73)
        self.assertEqual(result["requires_review"], 29)
        self.assertEqual(
            [s["label"] for s in data["stages"]],
            ["Validation", "Reconciliation", "Auditing", "Documentation"],
        )
        stages = {s["id"]: s for s in data["stages"]}
        self.assertEqual(stages["validation"]["status"], "Completed with Exceptions")
        fresh = self.ws.revalidate(self.sid)
        field_exceptions = {
            i
            for i, w in fresh.items()
            if any(f.get("validation_errors") for f in w["supporting_facts"].values())
        }
        self.assertTrue(field_exceptions)
        self.assertEqual(set(stages["validation"]["exception_case_ids"]), field_exceptions)
        self.assertEqual(stages["auditing"]["status"], "Completed with Exceptions")
        self.assertEqual(len(stages["auditing"]["exception_case_ids"]), 29)
        self.assertEqual(stages["documentation"]["completed_checks"], 102)
        self.assertEqual(len({s["started_at"] for s in data["stages"][:3]}), 1)
        self.assertEqual(len({s["completed_at"] for s in data["stages"][:3]}), 1)
        for s in data["stages"]:
            self.assertGreaterEqual(s["completed_at"], s["started_at"])
            self.assertTrue(s["event_ids"])
        self.assertEqual([len(o["case_ids"]) for o in data["outcomes"]], [73, 73, 29, 0])
        self.assertFalse(any(w["status"] == "Closed" for w in self.ws.snapshot()["items"]))

    def test_examples_are_real_source_fields_calculations_issues_and_events(self):
        _, data = self.run_close()
        current = self.ws.revalidate(self.sid)
        with self.ws.database(self.ws.directory(self.sid) / "journal.sqlite3") as conn:
            docs = self.ws.documents(conn)
            events = [
                json.loads(r[0]) for r in self.ws.rows(conn, "SELECT body FROM workflow_events")
            ]
        by_doc = {d["document_id"]: d for d in docs}
        event_ids = {e["id"] for e in events}
        for s in data["stages"]:
            self.assertTrue(s["examples"])
            self.assertTrue(set(s["source_document_ids"]) <= by_doc.keys())
            self.assertEqual(
                set(s["source_document_ids"]),
                {did for i in s["case_ids"] for did in current[i]["source_documents"]},
            )
            for ex in s["examples"]:
                w = current[ex["item_id"]]
                for d in ex["sources"]:
                    self.assertEqual(by_doc[d["document_id"]]["file_hash"], d["file_hash"])
                    self.assertTrue(
                        self.ws.pdf(self.sid, d["file_hash"]).read_bytes().startswith(b"%PDF-")
                    )
                if s["id"] == "validation":
                    f = next(
                        f
                        for f in w["supporting_facts"].values()
                        if f["document_id"] == ex["source_document_id"]
                    )
                    self.assertEqual(f["fields"][ex["field"]], ex["value"])
                    self.assertEqual(f["validation_errors"], [])
                    self.assertTrue(ex["evidence"])
                    self.assertTrue(
                        all(
                            c["document_id"] == ex["source_document_id"]
                            and c["source_record_reference"] == ex["field"]
                            for c in ex["evidence"]
                        )
                    )
                if s["id"] == "reconciliation":
                    self.assertEqual(ex["comparison"], w["financial_impact"])
                if s["id"] == "auditing":
                    self.assertFalse(w["automation_eligible"])
                    self.assertEqual(ex["issue"], w["eligibility_reason"])
                if s["id"] == "documentation":
                    self.assertTrue(ex["event_references"])
                    self.assertTrue({e["id"] for e in ex["event_references"]} <= event_ids)

    def test_selected_eligible_scope_never_invents_auditing_exception(self):
        items = [w for w in self.snap["items"] if w["automation_eligible"]]
        _, d = self.run_close(self.body(items))
        audit = next(s for s in d["stages"] if s["id"] == "auditing")
        self.assertEqual(audit["status"], "Completed")
        self.assertEqual(audit["examples"], [])
        self.assertEqual(audit["exception_case_ids"], [])
        self.assertEqual(len(d["selected_ids"]), 73)
        self.assertEqual(len(d["outcomes"][2]["case_ids"]), 0)
        for s in d["stages"]:
            self.assertTrue(set(s["case_ids"]) <= set(d["selected_ids"]))

    def test_idempotent_replay_and_read_only_reconnection(self):
        b = self.body()
        result, d = self.run_close(b)
        history = d["events"]
        self.assertEqual(selected_operation(self.ws, self.sid, "close", b), result)
        self.assertEqual(read_execution(self.ws, self.sid, b.operation_id), d)
        self.assertEqual(
            read_execution(DocumentWorkspace(self.store), self.sid, b.operation_id)["events"],
            history,
        )
        self.assertEqual(len(read_execution(self.ws, self.sid)["operations"]), 1)

    def test_missing_source_cannot_be_presented_as_validated(self):
        w = next(w for w in self.snap["items"] if w["automation_eligible"])
        with self.ws.database(self.ws.directory(self.sid) / "journal.sqlite3") as conn:
            doc = next(
                d for d in self.ws.documents(conn) if d["file_hash"] in w["supporting_facts"]
            )
        (self.ws.directory(self.sid) / "documents" / doc["filename"]).unlink()
        result, d = self.run_close(self.body([w]))
        self.assertEqual(result["blocked"], 1)
        val = d["stages"][0]
        self.assertEqual(val["status"], "Completed with Exceptions")
        self.assertNotIn(w["work_item_id"], val["case_ids"])
        self.assertEqual(val["examples"], [])
        self.assertEqual(d["outcomes"][0]["case_ids"], [])

    def test_revalidation_failure_records_no_false_completed_stage_or_secret(self):
        b = self.body()
        with patch.object(
            self.ws,
            "revalidate",
            side_effect=RuntimeError("sensitive provider/key data MUST NOT APPEAR"),
        ):
            with self.assertRaises(RuntimeError):
                selected_operation(self.ws, self.sid, "close", b)
        d = read_execution(self.ws, self.sid, b.operation_id)
        self.assertEqual(d["status"], "interrupted")
        self.assertEqual(
            [s["status"] for s in d["stages"]], ["Failed", "Failed", "Failed", "Not Started"]
        )
        self.assertFalse(any(s["completed_at"] for s in d["stages"]))
        self.assertNotIn("MUST NOT APPEAR", json.dumps(d))
        self.assertTrue(all(not o["case_ids"] for o in d["outcomes"]))

    def test_partial_item_failure_only_counts_committed_preparations(self):
        from contract_to_cash.web.human_review import prepare

        called = False

        def fail_one(*args):
            nonlocal called
            prepare(*args)
            if not called:
                called = True
                raise RuntimeError("item-local failure")

        with patch("contract_to_cash.web.human_review.prepare", side_effect=fail_one):
            result, d = self.run_close()
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["prepared_for_review"], 72)
        self.assertEqual(len(d["outcomes"][0]["case_ids"]), 72)
        self.assertEqual(d["stages"][3]["status"], "Completed with Exceptions")
        self.assertEqual(d["stages"][3]["completed_checks"], 101)
        self.assertEqual(self.ws.snapshot()["metrics"]["awaiting_review"], 72)

    def test_documentation_rollback_and_retry_keep_distinct_attempt_history(self):
        b = self.body()
        with patch.object(Execution, "documented", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                selected_operation(self.ws, self.sid, "close", b)
        interrupted = read_execution(self.ws, self.sid, b.operation_id)
        self.assertEqual(interrupted["stages"][3]["status"], "Failed")
        self.assertEqual(interrupted["outcomes"][0]["case_ids"], [])
        self.assertEqual(self.ws.snapshot()["metrics"]["awaiting_review"], 0)
        _, done = self.run_close(b)
        self.assertNotEqual(done["attempt_id"], interrupted["attempt_id"])
        self.assertEqual(len(done["outcomes"][0]["case_ids"]), 73)
        self.assertTrue(
            {e["id"] for e in interrupted["events"]} <= {e["id"] for e in done["events"]}
        )

    def test_restart_recovery_never_fabricates_completion(self):
        b = self.body()
        fingerprint = hashlib.sha256(
            encoded(dict(kind="selected", action="close", body=b.model_dump())).encode()
        ).hexdigest()
        with self.ws.database(self.ws.directory(self.sid) / "journal.sqlite3") as conn:
            with conn:
                self.ws.execute(
                    conn,
                    "INSERT INTO workflow_operations VALUES (?,?,?,?)",
                    (
                        b.operation_id,
                        fingerprint,
                        "running",
                        encoded(dict(kind="selected", action="close", operation_id=b.operation_id)),
                    ),
                )
            Execution(
                self.ws, conn, self.sid, b
            )  # Actual entry milestone; simulate termination before revalidation.
        reopened = DocumentWorkspace(self.store)
        reopened.initialize()
        d = read_execution(reopened, self.sid, b.operation_id)
        self.assertEqual(d["status"], "interrupted")
        self.assertEqual(
            [s["status"] for s in d["stages"]], ["Failed", "Failed", "Failed", "Not Started"]
        )
        self.assertEqual(self.ws.snapshot()["metrics"]["awaiting_review"], 0)

    def test_milestone_immutability_session_isolation_and_retention(self):
        _, d = self.run_close()
        event = d["events"][0]
        with self.ws.database(self.ws.directory(self.sid) / "journal.sqlite3") as conn, conn:
            with self.assertRaises(sqlite3.IntegrityError):
                self.ws.execute(
                    conn,
                    "UPDATE workflow_events SET body=? WHERE json_extract(body,'$.id')=?",
                    ("{}", event["id"]),
                )
        new = self.ws.load(True, self.sid, command(expected_session=self.sid))
        old = read_execution(self.ws, self.sid, d["operation_id"])
        self.assertTrue(old["read_only"])
        self.assertEqual(old["stages"], d["stages"])
        with self.assertRaises(StoreError):
            read_execution(self.ws, new["session_id"], d["operation_id"])
        self.assertEqual(read_execution(self.ws, new["session_id"])["operations"], [])

    def test_historical_uninstrumented_work_is_not_reconstructed_as_execution(self):
        b = command()
        # Execute the original workflow without the new observer, as historical runs did.
        with patch("contract_to_cash.web.work_execution.Execution", return_value=None):
            self.ws.perform(self.sid, "routine", b)
        d = read_execution(self.ws, self.sid, b.operation_id)
        self.assertFalse(d["instrumented"])
        self.assertTrue(all(s["status"] == "Not Applicable" for s in d["stages"]))
        self.assertEqual(read_execution(self.ws, self.sid)["operations"], [])

    def test_prepared_history_remains_distinct_from_current_human_review(self):
        _, d = self.run_close()
        approve_pending(self.ws, self.sid)
        after = read_execution(self.ws, self.sid, d["operation_id"])
        self.assertEqual(after["stages"], d["stages"])
        self.assertEqual(len(after["outcomes"][0]["case_ids"]), 73)
        self.assertEqual(after["outcomes"][1]["case_ids"], [])
        self.assertEqual(self.ws.snapshot()["metrics"]["reviewed_closed"], 73)
