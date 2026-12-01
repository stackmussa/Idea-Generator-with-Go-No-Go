import { useState } from "react";
import { useWorkspace } from "../app/Workspace";
import {
  Button,
  Dialog,
  EmptyState,
  ErrorState,
  EvidenceCard,
  Icon,
  PageHeading,
  Panel,
  Skeleton,
  Status,
} from "../components/ui";
import type { Niche } from "../services/contracts";
import { demoNiches } from "../fixtures/preview";

export function TrendChart({ niche }: { niche: Niche }) {
  const values = niche.trend.monthly;
  const max = Math.max(1, ...values.map((point) => point.count));
  return (
    <figure className="trend-chart">
      <div
        className="bar-chart"
        role="img"
        aria-label={`${niche.name} sampled publications: ${values.map((v) => `${v.month}: ${v.count}`).join("; ")}`}
      >
        {values.map((point) => (
          <div
            key={point.month}
            className="bar-slot"
            title={`${point.month}: ${point.count}`}
          >
            <span style={{ height: `${(point.count / max) * 100}%` }} />
          </div>
        ))}
      </div>
      <figcaption>
        <span>{values[0]?.month}</span>
        <span>Sampled publications / month</span>
        <span>{values.at(-1)?.month}</span>
      </figcaption>
    </figure>
  );
}
export function NichesPage() {
  const { demo, analysis, loadAnalysis, profile } = useWorkspace();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [query, setQuery] = useState("");
  const [trend, setTrend] = useState("all");
  const [source, setSource] = useState("");
  const [months, setMonths] = useState(12);
  const [selected, setSelected] = useState<Niche | null>(null);
  async function load() {
    setError(null);
    setLoading(true);
    try {
      await loadAnalysis({ months, ...(source ? { source } : {}) });
    } catch (failure) {
      setError(failure);
    } finally {
      setLoading(false);
    }
  }
  const groups = (demo ? demoNiches : analysis?.niches || []).filter(
    (group) =>
      group.name.toLowerCase().includes(query.toLowerCase()) &&
      (trend === "all" || group.trend.label === trend),
  );
  return (
    <>
      <PageHeading
        eyebrow="Find a space worth exploring"
        title="Niches & trends"
        description="Observe patterns in the corpus. Follow every claim back to its source."
      >
        <Status state={demo ? "demo" : error ? "unavailable" : "connected"} />
      </PageHeading>
      <div className="callout subtle">
        <Icon name="info" />
        <span>
          These are sampled publication patterns, not market forecasts. Sparse
          coverage returns <strong>Insufficient data</strong>; a quiet chart
          does not prove an empty market.
        </span>
      </div>
      <Panel className="filter-panel">
        <label className="search-field">
          <Icon name="search" />
          <input
            aria-label="Filter niches"
            placeholder="Find a niche…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <label className="compact-label">
          Trend
          <select value={trend} onChange={(e) => setTrend(e.target.value)}>
            <option value="all">All observations</option>
            <option value="rising">Rising</option>
            <option value="flat">Flat</option>
            <option value="saturated">Saturated</option>
            <option value="insufficient_data">Insufficient data</option>
          </select>
        </label>
        <label className="compact-label">
          Source
          <select
            value={source}
            disabled={demo}
            onChange={(e) => setSource(e.target.value)}
          >
            <option value="">All sources</option>
            <option value="github">GitHub</option>
            <option value="hackernews">Hacker News</option>
            <option value="stackexchange">Stack Exchange</option>
          </select>
        </label>
        <label className="compact-label">
          Window
          <select
            value={months}
            disabled={demo}
            onChange={(e) => setMonths(Number(e.target.value))}
          >
            <option value={6}>6 months</option>
            <option value={12}>12 months</option>
            <option value={24}>24 months</option>
          </select>
        </label>
        <Button
          onClick={() => void load()}
          disabled={loading || demo || !profile}
        >
          {loading ? "Analyzing…" : "Load analysis"}
        </Button>
      </Panel>
      {!profile && !demo && (
        <p className="field-help">
          Save your student profile to use authenticated niche analysis.
        </p>
      )}
      {error != null ? (
        <ErrorState error={error} retry={() => void load()} />
      ) : loading ? (
        <Skeleton lines={6} />
      ) : !demo && !analysis ? (
        <Panel>
          <EmptyState
            icon="chart"
            title="A map starts with observations."
            action={
              <Button onClick={() => void load()} disabled={!profile}>
                Load current niche analysis
              </Button>
            }
          >
            Read the current corpus through the gateway. This can take a few
            seconds; no new public-source collection is triggered.
          </EmptyState>
        </Panel>
      ) : (
        <>
          <div className="section-heading inline">
            <div>
              <h2>
                {groups.length} {groups.length === 1 ? "space" : "spaces"} to
                inspect
              </h2>
              <p>
                {demo
                  ? "Synthetic preview · no live research"
                  : `${analysis?.total_cards.toLocaleString()} real cards · ${Object.keys(analysis?.sources || {}).length} sources · as of ${analysis?.as_of}`}
              </p>
            </div>
            <span className="metadata">Niche memberships can overlap.</span>
          </div>
          <div className="two-grid niche-grid">
            {groups.map((group) => (
              <Panel key={group.id} className="niche-card">
                <div className="row between">
                  <span className="feature-icon">
                    <Icon name={group.id === "education" ? "book" : "layers"} />
                  </span>
                  <span className={`trend-label ${group.trend.label}`}>
                    {group.trend.label.replaceAll("_", " ")}
                  </span>
                </div>
                <h2>{group.name}</h2>
                <p>
                  {group.count.toLocaleString()} card memberships ·{" "}
                  {group.gaps.length}{" "}
                  {group.gaps.length === 1
                    ? "need candidate"
                    : "need candidates"}
                </p>
                <TrendChart niche={group} />
                <div className="row between">
                  <span className="metadata">
                    {group.trend.slope.toFixed(2)} records / month slope
                  </span>
                  <Button
                    variant="secondary"
                    onClick={() => setSelected(group)}
                  >
                    Inspect evidence
                  </Button>
                </div>
              </Panel>
            ))}
          </div>
          {groups.length === 0 && (
            <EmptyState icon="search" title="No matching niches">
              Try another name or trend filter. No result is a useful
              observation too.
            </EmptyState>
          )}
          {!demo && analysis && (
            <details className="methodology">
              <summary>How to interpret this map</summary>
              <ul>
                {analysis.limitations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              <p className="metadata">
                Rule version {analysis.version} · revision{" "}
                {analysis.corpus_revision.slice(0, 12)}
              </p>
            </details>
          )}
        </>
      )}
      {selected && (
        <Dialog wide title={selected.name} onClose={() => setSelected(null)}>
          <div className="row wrap">
            <span className={`trend-label ${selected.trend.label}`}>
              {selected.trend.label.replaceAll("_", " ")}
            </span>
            <span className="metadata">{selected.count} memberships</span>
          </div>
          <TrendChart niche={selected} />
          <p>{selected.trend.reason}</p>
          <h3>Need candidates</h3>
          {selected.gaps.length ? (
            selected.gaps.map((gap) => (
              <section className="gap-card" key={gap.id}>
                <div className="row between">
                  <h4>{gap.need}</h4>
                  <span className="tag">{gap.status.replaceAll("_", " ")}</span>
                </div>
                <p>{gap.opportunity}</p>
                {gap.evidence.map((item) => (
                  <EvidenceCard key={item.evidence_id} item={item} />
                ))}
              </section>
            ))
          ) : (
            <div className="callout">
              No supported gap candidate was returned. That does not establish
              that no opportunity exists.
            </div>
          )}
          <h3>Trend references</h3>
          {selected.trend.evidence.length ? (
            selected.trend.evidence.map((item) => (
              <EvidenceCard key={item.evidence_id} item={item} />
            ))
          ) : (
            <p className="muted">
              {demo
                ? "Demo charts have no real references."
                : "No references in the comparison window. Current-month observations are excluded."}
            </p>
          )}
          <details className="member-ids">
            <summary>Supporting card IDs ({selected.card_ids.length})</summary>
            <p>
              {selected.card_ids.join(" · ") ||
                "Synthetic preview: no actual card IDs."}
            </p>
          </details>
        </Dialog>
      )}
    </>
  );
}
