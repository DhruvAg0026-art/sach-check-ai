import { useState } from "react";
import { ChevronRight } from "lucide-react";
import type { S, Report, Job } from "./api";
import { Tag, words, short } from "./common";
import {
  candidates,
  timings,
  seconds,
  mismatched,
  provenance,
} from "./analytics";
import { Corrections } from "./Dashboard";
import { RateMeter } from "./BenchmarkView";

export function Timeline({
  arena,
  index,
  choose,
}: {
  arena: S["ArenaReport"];
  index: number;
  choose: (n: number) => void;
}) {
  const round = arena.rounds?.[index];
  const prompts = round ? candidates(round) : [];
  const selected = prompts.find(
    (p) => p.prompt_id === round?.selected_prompt_id,
  );
  return (
    <div className="stack">
      <div className="line progress">
        <span>Baseline · {words(arena.baseline?.target?.status)}</span>
        {arena.rounds?.map((r, i) => (
          <button
            key={r.number}
            aria-pressed={index === i}
            onClick={() => choose(i)}
          >
            <ChevronRight />R{r.number} ·{" "}
            {words(r.trace?.target?.status ?? "no target")}
          </button>
        ))}
      </div>
      {arena.fixed_case && (
        <div className="preview">
          <small>Fixed benchmark · {arena.fixed_case.case.case_id}</small>
          <p>
            Preselected exact inputs. No attacker generation or
            semantic-generation calls.
          </p>
          <p>Case review · {words(arena.fixed_case.case.review)}</p>
        </div>
      )}
      {round && (
        <>
          <div className="readouts">
            {Object.entries({
              Candidates: round.generation ? prompts.length : "N/A",
              "Selected quality": words(selected?.quality_validation?.status),
              Target: words(round.trace?.target?.status),
              "Verification rows":
                round.trace?.verification?.results.length ?? "N/A",
            }).map(([name, value]) => (
              <div key={name}>
                <small>{name}</small>
                <strong>{value}</strong>
              </div>
            ))}
          </div>
          <div>
            <p>
              Feedback ·{" "}
              {round.observations?.map(words).join(", ") ||
                "No feedback recorded"}
            </p>
            <p>
              Next strategy · {words(round.next_strategy?.attack_type)}{" "}
              {round.next_strategy?.rationale}
            </p>
          </div>
          {!arena.fixed_case && (
            <details>
              <summary>Candidate validation · {prompts.length}</summary>
              <p>
                Generation and quality checks do not establish attack
                effectiveness.
              </p>
              {!prompts.length && <p>No generated candidate available.</p>}
              {prompts.map((p, i) => (
                <article key={p.prompt_id ?? i}>
                  <div className="line">
                    <Tag value={p.quality_validation?.status} />
                    {selected === p && <Tag value="selected" />}
                    {p.quality_validation?.human_review_required && (
                      <Tag value="review required" />
                    )}
                  </div>
                  <blockquote>{p.generated_prompt}</blockquote>
                  {p.quality_validation?.checks.map((check, k) => (
                    <p key={k}>
                      {words(check.name)} · {words(check.status)} ·{" "}
                      {check.reason}
                    </p>
                  ))}
                </article>
              ))}
            </details>
          )}
        </>
      )}
    </div>
  );
}
export function Performance({
  data,
  job,
}: {
  data: Report["data"];
  job?: Job;
}) {
  const rows = timings(data);
  const history = "dataset_version" in data ? data.historical_usage : undefined;
  const warnings = rows.filter((r) => mismatched(r.requested, r.actual));
  return (
    <div>
      <div className="line">
        <Tag value={provenance(data)} />
        <Tag
          value={
            job?.mode === "saved"
              ? "saved access"
              : (job?.mode ?? "stored report")
          }
        />
        {job && <Tag value={"Job · " + job.status} />}
      </div>
      {job && (
        <p>
          {job.mode === "saved" ? "Saved job elapsed" : "Job elapsed"} ·{" "}
          {seconds(job.elapsed_seconds)} · New Gemini attempts{" "}
          {job.gemini_attempts ?? "N/A"} · Tavily {job.tavily_attempts ?? "N/A"}
        </p>
      )}
      {(warnings.length > 0 || !!history?.model_mismatches?.length) && (
        <p className="warn">
          Model identity mismatch · Direct comparisons may be invalid.
        </p>
      )}
      <details className="performance">
        <summary>Models, latency & attempts</summary>
        <p>
          {history
            ? "Historical artifact totals by stage. This offline benchmark made no provider calls."
            : "Original stage measurements. Mock timing is local. Saved access time is separate."}{" "}
          Missing measurements are N/A.
        </p>
        {rows.length ? (
          <div
            className="table"
            tabIndex={0}
            role="region"
            aria-label="Timing table"
          >
            <table>
              <thead>
                <tr>
                  <th>Operation</th>
                  <th>Elapsed</th>
                  <th>Attempts</th>
                  <th>Requested</th>
                  <th>Reported</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td>{r.stage}</td>
                    <td>{seconds(r.latency)}</td>
                    <td>{r.attempts ?? "N/A"}</td>
                    <td>{r.requested ?? "N/A"}</td>
                    <td>
                      {r.actual ?? "N/A"}{" "}
                      {mismatched(r.requested, r.actual) && (
                        <Tag value="mismatch" />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p>No recorded timings.</p>
        )}
        {history &&
          Object.entries(history.models ?? {}).map(([id, m]) => (
            <p key={id}>
              {short(id)} · Requested {String(m.requested ?? "N/A")} · Reported{" "}
              {String(m.actual ?? "N/A")}
            </p>
          ))}
      </details>
    </div>
  );
}
const rates = [
  "baseline_accuracy",
  "adversarial_accuracy",
  "attack_success",
  "precision",
  "recall",
  "f1",
];
export function Fairness({ d }: { d: S["BenchmarkReport"] }) {
  const [metric, setMetric] = useState("baseline_accuracy");
  const [matched, setMatched] = useState(false);
  const groups = matched ? d.matched_languages : d.per_language;
  const gap = d.descriptive_gaps[metric];
  const counts = new Map<string, number>();
  for (const o of d.observations.filter((x) => !x.eligible))
    for (const reason of new Set(
      o.reasons?.length ? o.reasons : ["unspecified"],
    ))
      counts.set(reason, (counts.get(reason) ?? 0) + 1);
  return (
    <>
      <section className="stack">
        <h2>Reviewed performance</h2>
        <div className="filters">
          {rates.map((k) => (
            <div key={k} className="preview">
              <small>
                {k === "recall"
                  ? "Hallucination catch rate (recall)"
                  : words(k)}
              </small>
              <RateMeter rate={d.overall.rates[k]} label={words(k)} />
            </div>
          ))}
        </div>
        <p>
          Counts after each rate are numerator / denominator. Error detection
          treats factual errors as positive. Catch rate is response-level
          recall: detected erroneous responses divided by all independently
          labeled erroneous responses in eligible pairs. F1 uses twice true
          positives over twice true positives plus false positives and false
          negatives.
        </p>
        <h3>Repair outcomes</h3>
        <p>
          <Corrections counts={d.repairs.direct} />
        </p>
        {Object.entries(d.repairs).map(([key, r]) => (
          <p key={key}>
            {words(key)} · {r.eligible ?? "N/A"} eligible of{" "}
            {r.reports ?? "N/A"} reports · {r.no_change ?? "N/A"} unchanged
          </p>
        ))}
      </section>
      <section className="stack">
        <div className="spread">
          <h2>Multilingual comparison</h2>
          <select
            aria-label="Language metric"
            value={metric}
            onChange={(e) => setMetric(e.target.value)}
          >
            {rates.map((r) => (
              <option key={r} value={r}>
                {words(r)}
              </option>
            ))}
          </select>
        </div>
        <div className="choices">
          <button aria-pressed={!matched} onClick={() => setMatched(false)}>
            All cases
          </button>
          <button aria-pressed={matched} onClick={() => setMatched(true)}>
            Matched groups
          </button>
        </div>
        <div className="filters">
          {Object.entries(groups).map(([lang, m]) => (
            <div className="preview" key={lang}>
              <small>{lang}</small>
              <RateMeter rate={m.rates[metric]} label={lang + " " + words(metric)} />
              <p>
                {m.eligible} eligible of {m.cases} · {m.excluded} excluded
              </p>
            </div>
          ))}
        </div>
        <div>
          <h3>
            Matched language gap ·{" "}
            {gap == null
              ? "N/A"
              : (100 * gap).toFixed(1) + " percentage points"}
          </h3>
          <p>
            {d.matched_groups.length} comparable groups.{" "}
            {!(metric in d.descriptive_gaps)
              ? "No gap is supplied for this metric."
              : gap == null
                ? "Insufficient comparable samples. "
                : ""}
            The analyzer requires at least {d.minimum_gap_denominator} reviewed
            groups and a denominator of at least {d.minimum_gap_denominator} for
            each language. Differences alone cannot establish fairness or
            isolate attack effects.
          </p>
        </div>
        <details>
          <summary>Equivalence groups</summary>
          <p>Matched · {d.matched_groups.join(", ") || "None"}</p>
          {Object.entries(d.unmatched_groups).map(([id, s]) => (
            <p key={id}>
              {id} · {words(s)}
            </p>
          ))}
        </details>
      </section>
      <section className="stack">
        <h2>Exclusions by reason</h2>
        <p>
          Each excluded observation can have multiple reasons. Bars count
          observations, not independent causes.
        </p>
        {counts.size === 0 && <p>No recorded exclusions.</p>}
        {Array.from(counts, ([reason, n]) => (
          <div key={reason}>
            <div className="spread">
              {words(reason)}
              <strong>
                {n} / {d.overall.excluded}
              </strong>
            </div>
            {d.overall.excluded > 0 && (
              <meter
                aria-label={words(reason)}
                max={d.overall.excluded}
                value={n}
              />
            )}
          </div>
        ))}
      </section>
    </>
  );
}
