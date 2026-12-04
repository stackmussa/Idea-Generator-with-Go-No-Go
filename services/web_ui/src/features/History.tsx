import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { z } from "zod";
import { useWorkspace } from "../app/Workspace";
import { demoIdeas } from "../fixtures/preview";
import { versionSchema, type IdeaVersion } from "../services/contracts";
import {
  AppLink,
  Button,
  EmptyState,
  ErrorState,
  Icon,
  PageHeading,
  Panel,
  Skeleton,
  Status,
  formatDate,
} from "../components/ui";
import { ScoreBars } from "./Verdict";
import { EvaluationHistory, LiveCompare } from "./LiveWorkflow";

export function HistoryPage() {
  const { demo, ideas, loadIdeas, call } = useWorkspace();
  const location = useLocation();
  const [loading, setLoading] = useState(!demo);
  const [error, setError] = useState<unknown>(null);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("new");
  const [selected, setSelected] = useState(
    new URLSearchParams(location.search).get("idea") || "",
  );
  const [versions, setVersions] = useState<IdeaVersion[]>([]);
  const [versionError, setVersionError] = useState<unknown>(null);
  const [versionBusy, setVersionBusy] = useState(false);
  const [text, setText] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (demo) return;
    let active = true;
    loadIdeas()
      .catch((e) => {
        if (active) setError(e);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [demo, loadIdeas]);
  useEffect(() => {
    if (demo || !selected) return;
    let active = true;
    call(`/ideas/${selected}/versions`, z.array(versionSchema))
      .then((data) => {
        if (active) {
          setVersions(data);
          setVersionError(null);
        }
      })
      .catch((e) => {
        if (active) setVersionError(e);
      });
    return () => {
      active = false;
    };
  }, [selected, demo, call]);
  async function addVersion() {
    if (!selected || !text.trim()) return;
    setVersionBusy(true);
    setVersionError(null);
    try {
      const result = await call(`/ideas/${selected}/versions`, versionSchema, {
        method: "POST",
        data: { text },
      });
      setVersions((old) => [...old, result]);
      setText("");
      setMessage(
        `Text version ${result.version} saved. No verdict was calculated.`,
      );
    } catch (e) {
      setVersionError(e);
    } finally {
      setVersionBusy(false);
    }
  }
  const filtered = [...ideas]
    .filter((idea) => idea.title.toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) =>
      sort === "title"
        ? a.title.localeCompare(b.title)
        : sort === "old"
          ? a.created_at.localeCompare(b.created_at)
          : b.created_at.localeCompare(a.created_at),
    );
  return (
    <>
      <PageHeading
        eyebrow="A notebook that keeps its context"
        title="Ideas & history"
        description="Your saved drafts, append-only text versions and stored evaluations."
      >
        <Status state={demo ? "demo" : error ? "unavailable" : "connected"} />
      </PageHeading>
      {!demo && <EvaluationHistory />}
      <Panel className="filter-panel">
        <label className="search-field">
          <Icon name="search" />
          <input
            aria-label="Search saved ideas"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Find an idea…"
          />
        </label>
        <label className="compact-label">
          Sort
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="new">Newest first</option>
            <option value="old">Oldest first</option>
            <option value="title">Title A–Z</option>
          </select>
        </label>
        <AppLink className="button primary" to="/app/validate">
          <Icon name="plus" />
          New idea
        </AppLink>
      </Panel>
      {demo ? (
        <div className="two-grid">
          {demoIdeas
            .filter((idea) =>
              idea.title.toLowerCase().includes(query.toLowerCase()),
            )
            .map((idea) => (
              <Panel key={idea.id}>
                <span className="tag">Synthetic fixture</span>
                <h2>{idea.title}</h2>
                <p>{idea.summary}</p>
                <AppLink
                  to={`/app/verdicts/${idea.id}`}
                  className="button secondary"
                >
                  Open sample review
                </AppLink>
              </Panel>
            ))}
        </div>
      ) : loading ? (
        <Skeleton lines={4} />
      ) : error ? (
        <ErrorState
          error={error}
          retry={() => {
            setError(null);
            setLoading(true);
            void loadIdeas()
              .catch(setError)
              .finally(() => setLoading(false));
          }}
        />
      ) : (
        <div className="history-layout">
          <Panel>
            <div className="panel-heading">
              <h2>Saved drafts</h2>
              <span className="metadata">
                Loaded {ideas.length} · up to 100
              </span>
            </div>
            {filtered.length ? (
              filtered.map((idea) => (
                <button
                  className={`idea-list-item ${selected === idea.id ? "selected" : ""}`}
                  key={idea.id}
                  onClick={() => {
                    setSelected(idea.id);
                    setVersions([]);
                    setMessage("");
                    setText("");
                  }}
                >
                  <span className="list-icon">
                    <Icon name="book" />
                  </span>
                  <span>
                    <strong>{idea.title}</strong>
                    <small>
                      {formatDate(idea.created_at)} · {idea.source}
                    </small>
                  </span>
                  <Icon name="chevron" />
                </button>
              ))
            ) : (
              <EmptyState
                icon="book"
                title={query ? "No matching drafts" : "Your notebook is open."}
              >
                Save an idea from the Validate page to start an honest version
                history.
              </EmptyState>
            )}
          </Panel>
          <Panel>
            <div className="panel-heading">
              <h2>Text versions</h2>
              <span className="tag">No verdict recalculation</span>
            </div>
            {!selected ? (
              <EmptyState icon="clock" title="Select an idea">
                Inspect each saved text version and append a revision.
              </EmptyState>
            ) : (
              <>
                {versionError != null && <ErrorState error={versionError} />}
                <div className="version-list">
                  {versions.map((version) => (
                    <details key={version.version} open={versions.length === 1}>
                      <summary>
                        <span>Version {version.version}</span>
                        <small>{formatDate(version.created_at)}</small>
                      </summary>
                      <p className="saved-text">{version.text}</p>
                    </details>
                  ))}
                  {!versions.length && !versionError && <Skeleton lines={2} />}
                </div>
                <label>
                  Append a new text version
                  <textarea
                    rows={5}
                    maxLength={10000}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    placeholder="Write a clearer problem statement or revised scope…"
                  />
                </label>
                <Button
                  variant="secondary"
                  disabled={!text.trim() || versionBusy}
                  onClick={() => void addVersion()}
                >
                  {versionBusy ? "Saving…" : "Save text version"}
                </Button>
                {message && (
                  <p className="callout" role="status">
                    {message}
                  </p>
                )}
              </>
            )}
          </Panel>
        </div>
      )}
    </>
  );
}
export function ComparePage() {
  const { demo } = useWorkspace();
  return demo ? <ComparePreview /> : <LiveCompare />;
}
function ComparePreview() {
  const { demo, setDemo, ideas, loadIdeas, call } = useWorkspace();
  const [first, setFirst] = useState("");
  const [second, setSecond] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [contents, setContents] = useState<IdeaVersion[][]>([]);
  useEffect(() => {
    if (demo) return;
    let active = true;
    loadIdeas().catch((e) => {
      if (active) setError(e);
    });
    return () => {
      active = false;
    };
  }, [demo, loadIdeas]);
  useEffect(() => {
    if (demo || !first || !second) return;
    let active = true;
    Promise.all([
      call(`/ideas/${first}/versions`, z.array(versionSchema)),
      call(`/ideas/${second}/versions`, z.array(versionSchema)),
    ])
      .then((data) => {
        if (active) {
          setContents(data);
          setError(null);
        }
      })
      .catch((e) => {
        if (active) setError(e);
      });
    return () => {
      active = false;
    };
  }, [demo, first, second, call]);
  return (
    <>
      <PageHeading
        eyebrow="See the trade-offs together"
        title="Compare ideas"
        description="A side-by-side view of context, six dimensions and uncertainty."
      >
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      {!demo && (
        <div className="callout">
          <Icon name="info" />
          <span>
            Saved idea text is connected. Scored comparison requires M11 verdict
            results in Step 5.
          </span>
          <Button variant="secondary" onClick={() => setDemo(true)}>
            Open labeled demo
          </Button>
        </div>
      )}
      <div className="two-grid">
        {[0, 1].map((index) => (
          <Panel key={index}>
            <p className="eyebrow">
              {index === 0 ? "First direction" : "Second direction"}
            </p>
            {demo ? (
              <>
                <h2>
                  {index === 0 ? "Original scope" : "Narrower first release"}
                </h2>
                <p>DEMO IDEA · Study planning</p>
                <span className={`verdict-tag ${index === 0 ? "pivot" : "go"}`}>
                  {index === 0 ? "PIVOT · 67.5" : "GO · 72.0"}
                </span>
              </>
            ) : (
              <>
                <label>
                  Saved idea
                  <select
                    aria-label={
                      index === 0 ? "First saved idea" : "Second saved idea"
                    }
                    value={index === 0 ? first : second}
                    onChange={(e) => {
                      (index === 0 ? setFirst : setSecond)(e.target.value);
                      setContents([]);
                    }}
                  >
                    <option value="">Choose a draft</option>
                    {ideas.map((idea) => (
                      <option key={idea.id} value={idea.id}>
                        {idea.title}
                      </option>
                    ))}
                  </select>
                </label>
                <p className="saved-text">
                  {contents[index]?.at(-1)?.text ||
                    "Select two ideas to inspect their latest stored text."}
                </p>
              </>
            )}
          </Panel>
        ))}
      </div>
      {error != null && <ErrorState error={error} />}
      <Panel className="comparison-panel">
        <div className="panel-heading">
          <h2>Six-dimensional comparison</h2>
          <span className="metadata">Score 0–5</span>
        </div>
        {demo ? (
          <>
            <div className="chart-legend">
              <span>Original fixture</span>
              <span>Reduced-scope fixture</span>
            </div>
            <ScoreBars compare />
          </>
        ) : (
          <div className="comparison-placeholder">
            {[
              "Demand & pain",
              "Competition",
              "Differentiation",
              "Feasibility",
              "Risk",
              "Learning & portfolio",
            ].map((name) => (
              <div key={name}>
                <strong>{name}</strong>
                <span>—</span>
                <span>—</span>
              </div>
            ))}
            <p className="muted">
              No scored verdicts are available. Saving draft text does not
              calculate these dimensions.
            </p>
          </div>
        )}
      </Panel>
    </>
  );
}
