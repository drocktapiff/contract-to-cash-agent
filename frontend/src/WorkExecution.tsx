import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import './work-execution.css';
const RESPONSIBILITIES = [
  [
    'validation',
    'Validation',
    'Verify that contracts, invoices and payment records contain complete and consistent information.',
    'V',
  ],
  [
    'reconciliation',
    'Reconciliation',
    'Compare contractual terms, invoice values and available payment records to identify differences.',
    'R',
  ],
  [
    'auditing',
    'Auditing',
    'Identify inconsistencies, missing evidence, questionable financial records and unresolved exceptions.',
    'A',
  ],
  [
    'documentation',
    'Documentation',
    'Locate, organize and preserve supporting documents that justify operational decisions.',
    'D',
  ],
];
export function Responsibilities() {
  return (
    <section className="we-responsibilities" aria-label="Maya’s Responsibilities">
      <header>
        <h2>Maya’s Responsibilities</h2>
        <span>The repetitive groundwork · human accountability remains with Maya</span>
      </header>
      <div>
        {RESPONSIBILITIES.map(([id, label, description, icon]) => (
          <article key={id}>
            <span className="we-icon" aria-hidden="true">
              {icon}
            </span>
            <h3>{label}</h3>
            <p>{description}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
type Source = {
  document_type?: string;
  document_id: string;
  filename: string;
  file_hash: string;
  pdf_url: string;
};
type Example = {
  item_id: string;
  customer_id: string;
  customer_name: string;
  field?: string;
  value?: string;
  source_document_id?: string;
  result: string;
  issue?: string;
  comparison?: Record<string, unknown>;
  sources: Source[];
  evidence: unknown[];
  event_references?: unknown[];
};
type Stage = {
  id: string;
  label: string;
  description: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  completed_checks: number | null;
  case_ids: string[];
  source_document_ids: string[];
  exception_case_ids: string[];
  examples: Example[];
  event_ids: string[];
  failure?: string;
};
type Execution = {
  operation_id: string;
  attempt_id: string;
  instrumented: boolean;
  status: string;
  stages: Stage[];
  events: { id: string; at: string; type: string; details: Record<string, unknown> }[];
  outcomes: { id: string; label: string; case_ids: string[] }[];
  scope_note: string;
  read_only: boolean;
  current_cases: { id: string; customer_id: string; status: string }[];
};
const title = (s: string) => s.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());
const time = (s: string | null) => (s ? new Date(s).toLocaleString() : 'Not recorded');
export default function WorkExecution({
  sid,
  revision,
  request,
  onContinue,
  onOpen,
  onRetry,
}: {
  sid: string;
  revision: unknown;
  request: { id: string; sid: string; error?: string } | null;
  onContinue: () => void;
  onOpen: (id: string) => void;
  onRetry: () => void;
}) {
  const [operations, setOperations] = useState<{ id: string; status: string; at: string }[]>([]),
    [id, setId] = useState(''),
    [visible, setVisible] = useState(false),
    [stored, setData] = useState<Execution | null>(null),
    [error, setError] = useState(''),
    [chosen, setChosen] = useState<{ label: string; ids: string[] } | null>(null),
    [query, setQuery] = useState(''),
    [page, setPage] = useState(0);
  const data = stored?.operation_id === id ? stored : null;
  const dialog = useRef<HTMLDialogElement>(null),
    opener = useRef<HTMLElement | null>(null),
    viewButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let live = true;
    void api<{ operations: typeof operations }>(
      `/document-workspace/sessions/${sid}/work-executions`,
    )
      .then((v) => {
        if (!live) return;
        setOperations(v.operations);
        if (!id && v.operations[0]) {
          setId((previous) => previous || v.operations[0].id);
          if (v.operations[0].status === 'running') setVisible(true);
        }
      })
      .catch((e) => live && setError((e as Error).message));
    return () => {
      live = false;
    };
  }, [sid, revision, visible]);
  useEffect(() => {
    if (request && request.sid === sid) {
      setId(request.id);
      setVisible(true);
      setChosen(null);
    }
  }, [request]);
  useEffect(() => {
    if (visible) {
      dialog.current?.showModal();
    } else if (dialog.current?.open) {
      dialog.current.close();
      (opener.current?.isConnected ? opener.current : viewButton.current)?.focus();
    }
  }, [visible]);
  useEffect(() => {
    if (!visible || !id) return;
    let live = true;
    let timer: number;
    setData((previous) => (previous?.operation_id === id ? previous : null));
    setChosen(null);
    setError('');
    async function poll() {
      try {
        const v = await api<Execution>(`/document-workspace/sessions/${sid}/work-executions/${id}`);
        if (!live) return;
        setData(v);
        setError('');
        if (v.status === 'running') timer = window.setTimeout(() => void poll(), 450);
      } catch (e) {
        if (!live) return;
        if (e instanceof ApiError && e.status === 404) {
          setError(
            request?.error
              ? 'The server did not confirm acceptance. Inspect saved work before retrying the original confirmation.'
              : 'Waiting for the server to record acceptance. No stage is claimed as running yet.',
          );
          if (!request?.error) timer = window.setTimeout(() => void poll(), 450);
        } else setError((e as Error).message);
      }
    }
    void poll();
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
  }, [sid, id, visible, revision, request]);
  const stages =
    data?.stages ??
    RESPONSIBILITIES.map(
      ([id, label, description]) =>
        ({
          id,
          label,
          description,
          status: 'Awaiting record',
          started_at: null,
          completed_at: null,
          completed_checks: null,
          case_ids: [],
          source_document_ids: [],
          exception_case_ids: [],
          examples: [],
          event_ids: [],
        }) as Stage,
    );
  const done = data?.status === 'completed',
    pending = data?.outcomes.find((o) => o.id === 'pending')?.case_ids.length ?? 0;
  const cases = (data?.current_cases ?? []).filter(
    (c) =>
      chosen?.ids.includes(c.id) &&
      `${c.id} ${c.customer_id} ${c.status}`.toLowerCase().includes(query.toLowerCase()),
  );
  function select(label: string, ids: string[]) {
    setChosen({ label, ids });
    setQuery('');
    setPage(0);
  }
  function open() {
    opener.current = document.activeElement as HTMLElement;
    setVisible(true);
  }
  return (
    <>
      <div className="we-entry">
        <span>Validation · Reconciliation · Auditing · Documentation</span>
        <button ref={viewButton} disabled={!id} onClick={open}>
          View Work Performed
        </button>
      </div>
      <dialog
        ref={dialog}
        className="we-dialog"
        aria-label="Ledgerline at Work"
        onCancel={(e) => {
          e.preventDefault();
          setVisible(false);
        }}
      >
        <header className="we-heading">
          <div>
            <span className="mw-eyebrow">AUTOMATION PREPARES · MAYA VERIFIES</span>
            <h2>Ledgerline at Work</h2>
            <p>Deterministic document validation and reconciliation. No live AI model request.</p>
          </div>
          <button onClick={() => setVisible(false)}>Close work execution</button>
        </header>
        <div className="we-record">
          <span>
            {data ? `Recorded operation · ${data.status}` : 'Waiting for recorded acceptance'}
          </span>
          {operations.length > 0 && (
            <label>
              Saved execution
              <select
                aria-label="Saved execution"
                value={id}
                onChange={(e) => setId(e.target.value)}
              >
                {!operations.some((o) => o.id === id) && (
                  <option value={id}>{id.slice(0, 8)} · current request</option>
                )}
                {operations.map((o) => (
                  <option key={o.id} value={o.id}>
                    {time(o.at)} · {o.id.slice(0, 8)} · {o.status}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {error && (
          <p role="status" className="we-notice">
            {error}
          </p>
        )}
        {request?.error && (
          <p className="we-notice">
            The browser did not confirm the POST response. This view reads saved records only.{' '}
            <button
              onClick={() => {
                setVisible(false);
                onRetry();
              }}
            >
              Retry original confirmation
            </button>
          </p>
        )}
        {done && <h3 className="we-performed">Work Performed by Ledgerline</h3>}
        {data && !data.instrumented && (
          <p>
            No execution milestones were recorded for this historical operation. No stages have been
            reconstructed as completed.
          </p>
        )}
        <p className="we-scope">
          Validation, Reconciliation and Auditing share one actual revalidation pass. Completed
          stages appear immediately; they are not replayed as live activity.
        </p>
        <div className="we-stages">
          {stages.map((s) => (
            <article
              key={s.id}
              className={'we-stage we-' + s.status.toLowerCase().replaceAll(' ', '-')}
              aria-label={s.label + ' execution'}
            >
              <header>
                <h3>{s.label}</h3>
                <span className="we-status">{s.status}</span>
              </header>
              <p>{s.description}</p>
              {s.completed_checks !== null && (
                <div className="we-stage-results">
                  <button onClick={() => select(s.label + ' · checked cases', s.case_ids)}>
                    {s.completed_checks} recorded case checks
                  </button>
                  <button onClick={() => select(s.label + ' · exceptions', s.exception_case_ids)}>
                    {s.exception_case_ids.length} exceptions
                  </button>
                </div>
              )}
              {s.failure && <p className="we-notice">{s.failure}</p>}
              <details>
                <summary>See What Ledgerline Did</summary>
                {s.examples.length ? (
                  s.examples.map((ex) => (
                    <div className="we-example" key={ex.item_id}>
                      <strong>
                        {ex.customer_name || ex.customer_id} · {ex.customer_id} · {ex.item_id}
                      </strong>
                      {ex.field && (
                        <dl>
                          <div>
                            <dt>Checked field</dt>
                            <dd>{ex.field}</dd>
                          </div>
                          <div>
                            <dt>Extracted value</dt>
                            <dd>{ex.value}</dd>
                          </div>
                          <div>
                            <dt>Source record</dt>
                            <dd>{ex.source_document_id}</dd>
                          </div>
                        </dl>
                      )}
                      {ex.comparison && (
                        <dl>
                          {Object.entries(ex.comparison).map(([k, v]) => (
                            <div key={k}>
                              <dt>
                                {(
                                  {
                                    expected_total: 'Contract-based expected total',
                                    invoiced_total: 'Invoiced total',
                                    difference: 'Calculated difference',
                                  } as Record<string, string>
                                )[k] ?? title(k)}
                              </dt>
                              <dd>{String(v ?? 'Unknown')}</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                      {ex.issue && <p className="we-issue">{ex.issue}</p>}
                      <p>{ex.result}</p>
                      <button
                        onClick={() => {
                          setVisible(false);
                          onOpen(ex.item_id);
                        }}
                      >
                        Open supporting work item
                      </button>
                      <div className="we-sources">
                        {ex.sources.map((d) => (
                          <a key={d.file_hash} href={d.pdf_url} target="_blank" rel="noreferrer">
                            Original PDF · {d.document_type ?? 'source'} · {d.document_id} ·{' '}
                            {d.filename}
                          </a>
                        ))}
                      </div>
                      <details>
                        <summary>Evidence and recorded provenance</summary>
                        <pre>
                          {JSON.stringify(
                            {
                              sources: ex.sources,
                              evidence: ex.evidence,
                              event_references: ex.event_references,
                            },
                            null,
                            2,
                          )}
                        </pre>
                      </details>
                    </div>
                  ))
                ) : (
                  <p>
                    {s.status === 'Running'
                      ? 'No result has been committed yet.'
                      : s.status === 'Awaiting record'
                        ? 'No backend result has been recorded yet.'
                        : s.status === 'Not Started'
                          ? 'This work has not started.'
                          : s.id === 'auditing'
                            ? 'No qualifying issue example was recorded in the selected scope.'
                            : 'No qualifying example was recorded for this responsibility in the selected scope.'}
                  </p>
                )}
              </details>
              <details>
                <summary>Operation references &amp; timestamps</summary>
                <p>
                  Started: {time(s.started_at)} · Completed: {time(s.completed_at)}
                </p>
                <small>
                  Operation {id} · Attempt {data?.attempt_id ?? 'Not yet recorded'}
                </small>
                <pre>
                  {JSON.stringify(
                    {
                      event_ids: s.event_ids,
                      case_ids: s.case_ids,
                      source_document_ids: s.source_document_ids,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </article>
          ))}
        </div>
        {done && (
          <section className="we-outcomes" aria-label="Recorded operation outcomes">
            {data.outcomes.map((o) => (
              <button key={o.id} onClick={() => select(o.label, o.case_ids)}>
                <strong>{o.case_ids.length}</strong>
                <span>{o.label}</span>
              </button>
            ))}
          </section>
        )}
        {chosen && (
          <section className="we-cases" aria-label="Execution contributing cases">
            <h3>
              {chosen.label} · {chosen.ids.length} references
            </h3>
            <label>
              Search operation cases
              <input
                type="search"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(0);
                }}
              />
            </label>
            {cases.slice(page * 10, page * 10 + 10).map((c) => (
              <button
                key={c.id}
                onClick={() => {
                  setVisible(false);
                  onOpen(c.id);
                }}
              >
                {c.customer_id} · {c.id} · {c.status}
              </button>
            ))}
            {chosen.ids.some((i) => !data?.current_cases.some((c) => c.id === i)) && (
              <p>
                Some attempted references are unavailable in this session. Their blocked outcomes do
                not grant access to another session.
              </p>
            )}
            {cases.length > 10 && (
              <nav>
                <button disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
                  Previous cases
                </button>
                <span>
                  {page + 1} / {Math.ceil(cases.length / 10)}
                </span>
                <button
                  disabled={(page + 1) * 10 >= cases.length}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next cases
                </button>
              </nav>
            )}
          </section>
        )}
        {done && (
          <section className="we-next">
            <div>
              <h3>Maya retains accountability</h3>
              <p>
                Ledgerline has prepared the routine checks. Maya must verify and approve eligible
                results before they are considered closed.
              </p>
            </div>
            <button
              className="mw-primary"
              disabled={!pending}
              onClick={() => {
                setVisible(false);
                onContinue();
              }}
            >
              Continue to Maya’s Review
            </button>
          </section>
        )}
        <footer>
          <p>{data?.scope_note}</p>
          <small>
            Saved evidence is historical. Original PDFs are integrity-checked when opened. No
            financial changes or model requests were made.
          </small>
        </footer>
      </dialog>
    </>
  );
}
