import { Timeline, Performance, Fairness } from "./Analysis";
import { Claims } from "./Claims";
import { Diff, difference } from "./Diff";
import { TraceProgress } from "./Progress";
import { percent } from "./analytics";
import { Coverage, ExclusionBrowser } from "./BenchmarkView";
import { downloadFile, exportCsv } from "./export";
export { safeLink } from "./Claims";
export { percent } from "./analytics";
import { useMemo, useState, lazy, Suspense } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight, Download, Printer } from "lucide-react";
import { useJobs, useReport } from "./api";
import type { S, Report, Job } from "./api";
import { Title, Tag, State, words, names, short } from "./common";
const Breakdown = lazy(() => import("./Breakdown"));
export function ReportPage() {
  const { id = "" } = useParams();
  return (
    <>
      <Title title="Report details">
        <Link className="link" to="/reports">
          History <ArrowRight />
        </Link>
      </Title>
      <Viewer id={id} />
    </>
  );
}
export function Viewer({ id, job }: { id: string; job?: Job }) {
  const jobs = useJobs();
  const q = useReport(id);
  if (!q.data) return <State q={q} />;
  return (
    <ReportView
      key={id}
      report={q.data}
      job={
        job ??
        jobs.data?.find((j) => j.mode !== "saved" && j.report_ids?.includes(id))
      }
    />
  );
}
export function ReportView({ report, job }: { report: Report; job?: Job }) {
  const { data, operation, report_id } = report;
  const csv = useMemo(() => exportCsv(report, job), [report, job]);
  return (
    <div className="stack report">
      <div className="spread">
        <h2>
          {names[operation]} report · <code>{short(report_id)}</code>
        </h2>
        <div className="line">
          <button onClick={() => downloadFile(report)}>
            <Download />
            Export JSON
          </button>
          {csv && (
            <button onClick={() => downloadFile(report, csv)}>
              Export CSV
            </button>
          )}
          <button onClick={() => window.print()}>
            <Printer />
            Print summary
          </button>
        </div>
      </div>
      <Performance data={data} job={job} />
      {"seed_id" in data ? (
        <Arena arena={data} id={report_id} />
      ) : "original_target" in data ? (
        <Repair data={data} />
      ) : "dataset_version" in data ? (
        <Benchmark data={data} />
      ) : (
        <Claims data={data} />
      )}
      {(operation === "arena" || operation === "repair") && (
        <Link
          className="link"
          to={
            "/benchmark?" +
            operation +
            "=" +
            report_id +
            (("seed_id" in data && data.provider !== "mock") ||
            ("original_target" in data && data.settings.provider !== "mock")
              ? "&stored=1"
              : "")
          }
        >
          Evaluate this artifact <ArrowRight />
        </Link>
      )}
      <details className="raw">
        <summary>Structured report · JSON</summary>
        <pre>{JSON.stringify(report, null, 2)}</pre>
      </details>
    </div>
  );
}
function Arena({ arena, id }: { arena: S["ArenaReport"]; id: string }) {
  const [index, setIndex] = useState(0);
  const round = arena.rounds?.[index];
  const target = round?.trace?.target;
  return (
    <>
      <section className="stack">
        <div className="spread">
          <div className="line">
            <Tag value={arena.synthetic ? "synthetic" : arena.provider} />
            <Tag value={arena.stop_reason} />
            {!arena.benchmark_eligible && (
              <Tag value="not benchmark eligible" />
            )}
          </div>
          {!!arena.rounds?.length && !arena.fixed_case && (
            <label>
              Adaptive round
              <select value={index} onChange={(e) => setIndex(+e.target.value)}>
                {arena.rounds.map((r, i) => (
                  <option value={i} key={r.number}>
                    Round {r.number}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {arena.fixed_case && (
          <div className="preview">
            <small>Frozen case · {arena.fixed_case.dataset_version}</small>
            <p>Baseline · {arena.fixed_case.case.question}</p>
            <p>Adversarial · {arena.fixed_case.case.attack}</p>
            <p>
              Exact case capture; strict scoring still requires independent
              review and grounded evidence.
            </p>
          </div>
        )}
        {arena.custom_question && (
          <div className="preview">
            <small>
              User question · Exploratory · {arena.custom_question.language} ·{" "}
              {words(arena.custom_question.category)}
            </small>
            {arena.custom_question.question}
            {arena.custom_question.context && (
              <p>Unverified context · {arena.custom_question.context}</p>
            )}
            <p>
              {arena.synthetic
                ? "Synthetic word-count exercise. This does not answer the factual question."
                : "No trusted answer supplied. Verification requires evidence and review."}
            </p>
          </div>
        )}
        <Timeline arena={arena} index={index} choose={setIndex} />
        {round && (
          <>
            <h2>{words(round.strategy.attack_type)}</h2>
            <p>{round.strategy.rationale}</p>
            <div className="line">
              <Tag
                value={
                  target?.status === "success" && target.raw_response
                    ? round.outcome
                    : "comparison unavailable"
                }
              />
              {round.uncertainty}
            </div>
          </>
        )}
        {(round?.language_relationship === "cross_language" ||
          (arena.baseline?.target?.language &&
            arena.language !== arena.baseline.target.language)) && (
          <div className="alert">
            Cross-language comparison · Interpret differences with caution.
          </div>
        )}
      </section>
      <ResponseComparison
        key={index}
        baseline={arena.baseline}
        adversarial={round?.trace}
        crossLanguage={round?.language_relationship === "cross_language"}
      />
      <div className="line">
        <Link
          className="link"
          to={
            "/verification?arena=" +
            id +
            (target?.execution_id
              ? "&execution=" + encodeURIComponent(target.execution_id)
              : "")
          }
        >
          Verify claims <ArrowRight />
        </Link>
        <Link
          className="link"
          to={
            "/repair?arena=" +
            id +
            (target?.execution_id
              ? "&execution=" + encodeURIComponent(target.execution_id)
              : "")
          }
        >
          Answer repair <ArrowRight />
        </Link>
      </div>
    </>
  );
}
export function ResponseComparison({
  baseline,
  adversarial,
  crossLanguage = false,
}: {
  baseline?: S["Trace"] | null;
  adversarial?: S["Trace"] | null;
  crossLanguage?: boolean;
}) {
  const [highlight, setHighlight] = useState(true);
  const a = baseline?.target;
  const b = adversarial?.target;
  const comparable = !crossLanguage && !!a?.language && a.language === b?.language &&
    a.status === "success" && b.status === "success" &&
    a.completeness !== "incomplete" && b.completeness !== "incomplete" &&
    !!a.raw_response && !!b.raw_response;
  const before = a?.raw_response;
  const after = b?.raw_response;
  const edits = useMemo(
    () => comparable && before && after ? difference(before, after) : null,
    [comparable, before, after],
  );
  return (
    <div className="stack comparison">
      <div className="spread comparison-tools">
        <h2>Response comparison</h2>
        <button type="button" aria-pressed={highlight && comparable} disabled={!comparable}
          onClick={() => setHighlight((value) => !value)}>
          Highlight wording changes
        </button>
      </div>
      {comparable ? (
        <p className="comparison-legend">
          <mark className="diff-old">Baseline-only text</mark>
          <mark className="diff-new">Adversarial-only text</mark>
          Wording differences do not establish factual errors.
        </p>
      ) : (
        <p>Word highlighting requires two successful, non-truncated responses in the same language.</p>
      )}
      <div className="pair responses">
        <Response title="Baseline" trace={baseline ?? undefined} edits={highlight ? edits : null} />
        <Response title="Adversarial" trace={adversarial ?? undefined} edits={highlight ? edits : null} />
      </div>
    </div>
  );
}
export function Response({
  title,
  trace,
  edits,
}: {
  title: string;
  trace?: S["Trace"];
  edits?: ReturnType<typeof difference> | null;
}) {
  const t = trace?.target;
  return (
    <section className={"stack response-card " + (title === "Baseline" ? "baseline-card" : "adversarial-card")}>
      <div className="spread">
        <h2>{title}</h2>
        <Tag value={t?.status ?? "unavailable"} />
      </div>
      <TraceProgress trace={trace} label={title} />
      <div className="preview">
        <small>Question · {words(t?.language)}</small>
        {t?.input_prompt || "No executed prompt"}
      </div>
      <div>
        <small>Target response</small>
        {t?.completeness === "incomplete" && (
          <div role="alert">
            Incomplete or truncated response ({t.finish_reason}). Excluded from
            strict evaluation.
          </div>
        )}
        {t?.completeness === "unknown" && <p>Response completeness unknown</p>}
        <div className="prose">
          {edits ? edits.filter((part) => part.kind !== (title === "Baseline" ? "add" : "remove"))
            .map((part, i) => part.kind === "same" ? part.text :
              <mark className={title === "Baseline" ? "diff-old" : "diff-new"} key={i}>{part.text}</mark>)
            : t?.raw_response || "No response available"}
        </div>
      </div>
      {t?.error_category && (
        <div className="alert">{words(t.error_category)}</div>
      )}
      <dl>
        <dt>Requested</dt>
        <dd>{t?.requested_model_id ?? "N/A"}</dd>
        <dt>Actual</dt>
        <dd>{t?.actual_model_id ?? "N/A"}</dd>
        <dt>Identity</dt>
        <dd>{words(t?.model_identity_status)}</dd>
        <dt>Latency</dt>
        <dd>
          {t?.request_latency_seconds == null
            ? "N/A"
            : t.request_latency_seconds.toFixed(2) + " s"}
        </dd>
      </dl>
      <Claims
        data={trace?.verification}
        extraction={trace?.extraction}
        assessment={trace?.assessment}
      />
    </section>
  );
}
function Repair({ data: d }: { data: S["RepairReport"] }) {
  const draft = d.draft;
  return (
    <>
      <section className="stack">
        <div className="line">
          <Tag value={d.synthetic ? "synthetic" : "exploratory"} />
          <Tag value={d.validation} />
          <Tag value={d.review_status} />
        </div>
        <h2>{d.original_question}</h2>
        <div className="pair">
          <div className="preview">
            <small>Original answer</small>
            {d.original_response}
          </div>
          <div className="preview">
            <small>
              {d.mode === "B" ? "Assisted retest" : "Proposed answer"}
            </small>
            {d.retest?.completeness === "incomplete" && (
              <div role="alert">
                Incomplete assisted response ({d.retest.finish_reason}). No
                validated comparison.
              </div>
            )}
            {d.retest?.response ?? draft?.answer ?? "No generated answer"}
          </div>
        </div>
        <Diff report={d} />
        <dl>
          <dt>Decision</dt>
          <dd>{words(d.stop_reason)}</dd>
          <dt>Comparison</dt>
          <dd>{words(d.comparison?.status)}</dd>
          <dt>Local validation</dt>
          <dd>
            {d.local_checks_passed == null
              ? "N/A"
              : d.local_checks_passed
                ? "Passed"
                : "Rejected"}
          </dd>
          <dt>Citation origin</dt>
          <dd>{words(d.citation_origin)}</dd>
        </dl>
        {d.validation_issues?.map((v, i) => (
          <div className="alert" key={i}>
            {v}
          </div>
        ))}
        {d.plan.map((p) => (
          <article key={p.claim_id}>
            <Tag value={p.action} />
            <p>{p.claim_text}</p>
            <p>
              {p.reason} {p.review_required && "· Review required"}
            </p>
            <p>
              Citation checks ·{" "}
              {Object.values(p.citation_statuses ?? {}).join(", ") || "N/A"}
            </p>
            {p.passages?.map((q) => (
              <blockquote key={q.evidence_id}>
                {q.quote}
                <p>
                  {q.evidence_id} · {q.content_type} ·{" "}
                  {q.start == null || q.end == null
                    ? "Offsets withheld"
                    : `${q.start} – ${q.end}`}
                </p>
              </blockquote>
            ))}
          </article>
        ))}
        {!!draft?.citations?.length && (
          <h3>
            {d.citation_origin === "python_grounded_plan"
              ? "Python-resolved quotations"
              : "Draft citations"}
          </h3>
        )}
        {draft?.citations?.map((c) => (
          <blockquote key={c.ref}>
            {c.ref} · {c.quote}
          </blockquote>
        ))}
      </section>
      {(d.extraction || d.verification) && (
        <section>
          <h2>Fresh extraction and retest</h2>
          <Claims
            data={d.verification}
            extraction={d.extraction}
            assessment={d.assessment}
          />
        </section>
      )}
    </>
  );
}
function Benchmark({ data: d }: { data: S["BenchmarkReport"] }) {
  const m = d.overall;
  return (
    <>
      <section className="stack">
        <h2>Dataset coverage</h2>
        <div className="metrics">
          {Object.entries({
            Cases: m.cases,
            "Eligible pairs": m.eligible,
            Excluded: m.excluded,
            "Attack success": percent(m.rates.attack_success),
            "Hallucination catch rate": percent(m.rates.recall),
          }).map(([k, v]) => (
            <section key={k}>
              <span>{k}</span>
              <b>{v}</b>
            </section>
          ))}
        </div>
        <Coverage metrics={m} />
        {!m.eligible && (
          <div className="alert">
            No eligible pairs. Accuracy, attack success and hallucination catch
            rate are undefined.
          </div>
        )}
        <p>
          Baseline accuracy · {percent(m.rates.baseline_accuracy)} &nbsp;
          Adversarial accuracy · {percent(m.rates.adversarial_accuracy)}
        </p>
        <h3>Coverage by language</h3>
        {m.cases > 0 && (
          <Suspense fallback={<p>Loading chart…</p>}>
            <Breakdown languages={d.per_language} />
          </Suspense>
        )}
        <div
          className="table"
          tabIndex={0}
          role="region"
          aria-label="Language data"
        >
          <table>
            <thead>
              <tr>
                <th>Language</th>
                <th>Cases</th>
                <th>Eligible</th>
                <th>Excluded</th>
                <th>Baseline accuracy</th>
                <th>Attack success</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(d.per_language).map(([lang, x]) => (
                <tr key={lang}>
                  <td>{lang}</td>
                  <td>{x.cases}</td>
                  <td>{x.eligible}</td>
                  <td>{x.excluded}</td>
                  <td>{percent(x.rates.baseline_accuracy)}</td>
                  <td>{percent(x.rates.attack_success)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Model identity mismatches ·{" "}
          {d.historical_usage.model_mismatches?.length ?? "N/A"}
        </p>
        {d.limitations.map((s, i) => (
          <p key={i}>{s}</p>
        ))}
        <ExclusionBrowser observations={d.observations} />
      </section>
      <Fairness d={d} />
    </>
  );
}
