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
  event_references?: { id: string; type: string; at: string }[];
  status?: string;
  checked_fields?: {
    document_id: string;
    fields: Record<string, unknown>;
    validation_errors: string[];
  }[];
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
  entries?: Example[];
  event_ids: string[];
  failure?: string;
};
type Execution = {
  operation_id: string;
  operation_kind?: string;
  attempt_id: string;
  instrumented: boolean;
  automatically_closed?: number | null;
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
  const [step, setStep] = useState(0);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [logQuery, setLogQuery] = useState('');
  const [logPage, setLogPage] = useState(0);
  const stageHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    setStep(0);
    setExpanded({});
    setLogQuery('');
    setLogPage(0);
  }, [id]);
  function navigate(next: number) {
    setStep(next);
    setChosen(null);
    setLogQuery('');
    setLogPage(0);
    requestAnimationFrame(() => stageHeading.current?.focus());
  }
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
  const stage = stages[Math.min(step, 3)];
  const entries = stage.entries ?? stage.examples;
  const matching = entries.filter((ex) =>
    `${ex.customer_name} ${ex.customer_id} ${ex.item_id} ${ex.issue ?? ''}`
      .toLowerCase()
      .includes(logQuery.toLowerCase()),
  );
  const logNames: Record<string, string> = {
    validation: 'Source extraction & required-field verification',
    reconciliation: 'Recorded financial comparison',
    auditing: 'Exception identified for human judgment',
    documentation: 'Source association & work-item audit recording',
  };
  return (
    <>
      <div className="we-entry">
        <span>Inspect saved processing results and original evidence.</span>
        <button ref={viewButton} disabled={!id} onClick={open}>
          View Work Completed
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
            <span className="mw-eyebrow">
              {done
                ? 'RECORDED EXECUTION · PRESENTER-CONTROLLED REPLAY'
                : 'ACTUAL PROCESSING RECORD'}
            </span>
            <h2>Ledgerline at Work</h2>
            <p>Deterministic document validation and reconciliation. No live AI model request.</p>
          </div>
          <button onClick={() => setVisible(false)}>Close work execution</button>
        </header>
        <div className="we-record">
          <span>
            {data
              ? `${data.operation_kind === 'selected_close' ? 'Selected administrative checks' : data.operation_kind === 'routine' ? 'Routine administrative processing' : 'Bulk administrative processing & exception routing'} · ${data.status}`
              : 'Waiting for recorded acceptance'}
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
        <nav className="we-sequence" aria-label="Execution stages">
          {stages.map((s, i) => (
            <button
              key={s.id}
              aria-current={step === i ? 'step' : undefined}
              onClick={() => navigate(i)}
            >
              <span>{i + 1}</span>
              <strong>{s.label}</strong>
              <small>{s.status}</small>
            </button>
          ))}
          <button
            disabled={!done}
            aria-current={step === 4 ? 'step' : undefined}
            onClick={() => navigate(4)}
          >
            <span>✓</span>
            <strong>Results</strong>
            <small>{done ? 'Recorded outcomes' : 'Not yet committed'}</small>
          </button>
        </nav>
        <div className="we-body">
          {error && (
            <p role="status" className="we-notice">
              {error}
            </p>
          )}
          {request?.error && (
            <p className="we-notice">
              The browser did not confirm the POST response. Saved records are read only.{' '}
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
          {data && !data.instrumented && (
            <p>
              No execution milestones were recorded for this historical operation. No stages have
              been reconstructed as completed.
            </p>
          )}
          {step < 4 ? (
            <section className="we-stage" aria-label={stage.label + ' execution'}>
              <header>
                <div>
                  <span className="mw-eyebrow">STAGE {step + 1} OF 4 · SAVED EVIDENCE</span>
                  <h3 tabIndex={-1} ref={stageHeading}>
                    {stage.label}
                  </h3>
                </div>
                <span className="we-status">{stage.status}</span>
              </header>
              <p className="we-scope">
                {step < 3
                  ? 'One shared revalidation pass: extraction, financial rules and exception classification. Entries below are case results within that pass, not separate calls or independently timed tasks.'
                  : 'Source associations and audit records committed with the work preparation. Preserving evidence does not authorize a billing change.'}
              </p>
              <div className="we-stage-results">
                {stage.completed_checks !== null && (
                  <>
                    <button
                      onClick={() => select(stage.label + ' · checked cases', stage.case_ids)}
                    >
                      {stage.completed_checks} recorded case checks
                    </button>
                    <button
                      onClick={() =>
                        select(stage.label + ' · exceptions', stage.exception_case_ids)
                      }
                    >
                      {stage.exception_case_ids.length} exceptions
                    </button>
                  </>
                )}
                <span>
                  {time(stage.started_at)} → {time(stage.completed_at)}
                </span>
              </div>
              {stage.failure && <p className="we-notice">{stage.failure}</p>}
              {!stage.entries && stage.examples.length > 0 && (
                <p className="we-notice">
                  This earlier execution retained representative examples only. A complete case log
                  was not recorded; no missing entries have been reconstructed.
                </p>
              )}
              <div className="we-log-heading">
                <h4>Recorded execution log</h4>
                <label>
                  Find a case
                  <input
                    type="search"
                    value={logQuery}
                    onChange={(e) => {
                      setLogQuery(e.target.value);
                      setLogPage(0);
                    }}
                  />
                </label>
              </div>
              {matching.slice(logPage * 6, logPage * 6 + 6).map((ex) => {
                const key = `${id}:${stage.id}:${ex.item_id}`;
                return (
                  <details
                    key={key}
                    className="we-log-entry"
                    open={!!expanded[key]}
                    onToggle={(e) => {
                      const isOpen = e.currentTarget.open;
                      setExpanded((prev) =>
                        prev[key] === isOpen ? prev : { ...prev, [key]: isOpen },
                      );
                    }}
                  >
                    <summary>
                      <span className="we-log-dot" aria-hidden="true" />
                      <span>
                        <strong>{logNames[stage.id]}</strong>
                        <small>
                          {ex.customer_name || ex.customer_id} · {ex.customer_id} · {ex.item_id} ·{' '}
                          {ex.sources.length} source references
                        </small>
                      </span>
                      <span className="we-status">{ex.status ?? stage.status}</span>
                      <span className="we-expand">Inspect evidence</span>
                    </summary>
                    <div className="we-example">
                      <p className="we-result">{ex.result}</p>
                      <div className="we-evidence-grid">
                        <div>
                          {ex.checked_fields?.map((doc) => (
                            <section className="we-field-group" key={doc.document_id}>
                              <h5>{doc.document_id} · extracted source values</h5>
                              <Fields fields={visibleFields(doc.fields).slice(0, 5)} />
                              {Object.keys(doc.fields).length > 5 && (
                                <details>
                                  <summary>All extracted fields</summary>
                                  <Fields fields={visibleFields(doc.fields).slice(5)} />
                                </details>
                              )}
                              <p>
                                {doc.validation_errors.length
                                  ? doc.validation_errors.join('; ')
                                  : 'No field-validation errors recorded for this source.'}
                              </p>
                            </section>
                          ))}
                          {ex.field && !ex.checked_fields && (
                            <Fields
                              fields={[
                                [ex.field, ex.value],
                                ['Source record', ex.source_document_id],
                              ]}
                            />
                          )}
                          {ex.comparison && (
                            <table className="we-comparison">
                              <caption>Deterministic financial comparison</caption>
                              <thead>
                                <tr>
                                  <th>Recorded measure</th>
                                  <th>Source-backed value</th>
                                </tr>
                              </thead>
                              <tbody>
                                {Object.entries(ex.comparison).map(([k, v]) => (
                                  <tr key={k}>
                                    <th scope="row">
                                      {(
                                        {
                                          expected_total: 'Contract-based expected total',
                                          invoiced_total: 'Invoiced total',
                                          difference: 'Calculated difference',
                                        } as Record<string, string>
                                      )[k] ?? title(k)}
                                    </th>
                                    <td>{String(v ?? 'Unknown')}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          )}
                          {ex.issue && (
                            <div className="we-issue">
                              <h5>Unresolved issue</h5>
                              <p>{ex.issue}</p>
                              <p>
                                Human judgment or additional authority required. No correction
                                authorized.
                              </p>
                            </div>
                          )}
                          {ex.event_references && (
                            <table>
                              <caption>Committed work-item audit records</caption>
                              <thead>
                                <tr>
                                  <th>Recorded action</th>
                                  <th>Time / reference</th>
                                </tr>
                              </thead>
                              <tbody>
                                {ex.event_references.map((ref) => (
                                  <tr key={ref.id}>
                                    <th scope="row">{title(ref.type)}</th>
                                    <td>
                                      {time(ref.at)}
                                      <code>{ref.id}</code>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          )}
                        </div>
                        <aside>
                          <h5>Original supporting documents</h5>
                          <div className="we-sources">
                            {ex.sources.map((d) => (
                              <a
                                key={d.file_hash}
                                href={d.pdf_url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                Original PDF · {d.document_type ?? 'source'} · {d.document_id}
                                <small>{d.filename}</small>
                              </a>
                            ))}
                          </div>
                          <button
                            onClick={() => {
                              setVisible(false);
                              onOpen(ex.item_id);
                            }}
                          >
                            Open supporting work item
                          </button>
                          <details>
                            <summary>Evidence & provenance references</summary>
                            <p>
                              Operation {id} · Attempt {data?.attempt_id ?? 'Not recorded'}
                            </p>
                            <pre>
                              {JSON.stringify(
                                {
                                  milestone_event_ids: stage.event_ids,
                                  sources: ex.sources,
                                  evidence: ex.evidence,
                                  field_citations: ex.checked_fields,
                                },
                                null,
                                2,
                              )}
                            </pre>
                          </details>
                        </aside>
                      </div>
                    </div>
                  </details>
                );
              })}
              {!matching.length && (
                <p className="we-empty">
                  {logQuery
                    ? 'No recorded entries match this search.'
                    : ['Running', 'Awaiting record', 'Not Started'].includes(stage.status)
                      ? 'No completed case results have been committed for this stage yet.'
                      : 'No qualifying case example was recorded in this scope. No executed subtask or exception is inferred.'}
                </p>
              )}
              {matching.length > 6 && (
                <nav className="we-log-pages" aria-label="Execution log pages">
                  <button disabled={!logPage} onClick={() => setLogPage((p) => p - 1)}>
                    Previous entries
                  </button>
                  <span>
                    {logPage * 6 + 1}–{Math.min(matching.length, logPage * 6 + 6)} of{' '}
                    {matching.length} recorded entries
                  </span>
                  <button
                    disabled={(logPage + 1) * 6 >= matching.length}
                    onClick={() => setLogPage((p) => p + 1)}
                  >
                    Next entries
                  </button>
                </nav>
              )}
              <details className="we-provenance">
                <summary>Shared operation references & timestamps</summary>
                <p>
                  Operation {id} · Attempt {data?.attempt_id ?? 'Not recorded'}
                </p>
                <pre>
                  {JSON.stringify(
                    {
                      event_ids: stage.event_ids,
                      case_ids: stage.case_ids,
                      source_document_ids: stage.source_document_ids,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </section>
          ) : (
            <section className="we-summary" aria-label="Recorded operation outcomes">
              <h3 ref={stageHeading} tabIndex={-1}>
                Work Performed by Ledgerline
              </h3>
              <p>
                Prepared administrative checks remain open until Maya explicitly verifies and
                approves them. Exception routing is not financial approval.
              </p>
              {data?.automatically_closed != null && (
                <p className="we-closure-count">
                  <strong>{data.automatically_closed} automatically closed</strong> · Preparation is
                  not approval.
                </p>
              )}
              <div className="we-outcomes">
                {data?.outcomes.map((o) => (
                  <button key={o.id} onClick={() => select(o.label, o.case_ids)}>
                    <strong>{o.case_ids.length}</strong>
                    <span>{o.label}</span>
                  </button>
                ))}
              </div>
              <div className="we-next">
                <h4>Maya retains accountability</h4>
                <p>
                  Ledgerline has prepared the routine checks. Maya must verify and approve eligible
                  results before they are considered closed.
                </p>
                <button
                  className="mw-primary"
                  disabled={!pending || data?.read_only}
                  onClick={() => {
                    setVisible(false);
                    onContinue();
                  }}
                >
                  Continue to Maya’s Review
                </button>
              </div>
            </section>
          )}
          {chosen && (
            <section className="we-cases" aria-label="Execution contributing cases">
              <h4>
                {chosen.label} · {chosen.ids.length} references
              </h4>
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
                  Some attempted references are unavailable in this session. No cross-session access
                  is granted.
                </p>
              )}
              {cases.length > 10 && (
                <nav>
                  <button disabled={!page} onClick={() => setPage((p) => p - 1)}>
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
        </div>
        <footer className="we-navigation">
          <button disabled={!step} onClick={() => navigate(step - 1)}>
            Previous Step
          </button>
          <span>
            {step < 4 ? `${step + 1} of 4 · ${stage.label}` : 'Recorded results'} · Navigation never
            reruns processing
          </span>
          <button
            className="mw-primary"
            disabled={step === 4 || (step === 3 && !done)}
            onClick={() => navigate(step + 1)}
          >
            Next Step
          </button>
        </footer>
      </dialog>
    </>
  );
}
function Fields({ fields }: { fields: [string, unknown][] }) {
  return (
    <table className="we-fields">
      <thead>
        <tr>
          <th>Extracted field</th>
          <th>Recorded value</th>
        </tr>
      </thead>
      <tbody>
        {fields.map(([k, v]) => (
          <tr key={k}>
            <th scope="row">{k}</th>
            <td>{String(v ?? 'Not recorded')}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function visibleFields(fields: Record<string, unknown>) {
  const priority = [
    'Invoice total',
    'Subscription amount',
    'Payment amount',
    'Contract status',
    'Effective date',
    'Document ID',
  ];
  return Object.entries(fields).sort(([a], [b]) => {
    const left = priority.indexOf(a),
      right = priority.indexOf(b);
    return (left < 0 ? 99 : left) - (right < 0 ? 99 : right);
  });
}
