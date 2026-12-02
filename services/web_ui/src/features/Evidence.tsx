import { useState, type FormEvent } from "react";
import { useWorkspace } from "../app/Workspace";
import { demoEvidence } from "../fixtures/preview";
import {
  searchResponseSchema,
  nicheIds,
  type Evidence,
} from "../services/contracts";
import {
  Button,
  Dialog,
  EmptyState,
  Icon,
  EvidenceCard,
  ErrorState,
  Skeleton,
  PageHeading,
  Panel,
  Status,
} from "../components/ui";

export function EvidencePage() {
  const { demo, call, profile } = useWorkspace();
  const [query, setQuery] = useState("");
  const [topic, setTopic] = useState("all");
  const [sort, setSort] = useState("title");
  const [source, setSource] = useState("");
  const [niche, setNiche] = useState("");
  const [since, setSince] = useState("");
  const [limit, setLimit] = useState(10);
  const [results, setResults] = useState<Evidence[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [method, setMethod] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [liveSelected, setLiveSelected] = useState<Evidence | null>(null);
  async function search(event: FormEvent) {
    event.preventDefault();
    if (!query.trim() || loading || demo) return;
    setLoading(true);
    setError(null);
    try {
      const result = await call("/evidence/search", searchResponseSchema, {
        method: "POST",
        timeout: 20000,
        data: {
          query: query.trim(),
          limit,
          ...(source ? { source } : {}),
          ...(niche ? { niche } : {}),
          ...(since ? { since } : {}),
        },
      });
      setResults(result.items);
      setMethod(result.method);
      setSubmittedQuery(query.trim());
      setSearched(true);
    } catch (failure) {
      setError(failure);
    } finally {
      setLoading(false);
    }
  }
  const [selected, setSelected] = useState<
    (typeof demoEvidence)[number] | null
  >(null);
  const items = demoEvidence
    .filter(
      (item) =>
        (item.title + item.quote).toLowerCase().includes(query.toLowerCase()) &&
        (topic === "all" || item.topic === topic),
    )
    .sort((a, b) =>
      sort === "title"
        ? a.title.localeCompare(b.title)
        : a.id.localeCompare(b.id),
    );
  return (
    <>
      <PageHeading
        eyebrow="Keep the sources in sight"
        title="Evidence library"
        description="A space for search, provenance and the details behind an observation."
      >
        <Status state={demo ? "demo" : error ? "unavailable" : "connected"} />
      </PageHeading>
      {!demo && (
        <Panel>
          <form onSubmit={search} className="form-stack">
            <label>
              Search evidence
              <input
                aria-label="Search evidence"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                minLength={1}
                maxLength={500}
                required
                placeholder="Describe a problem, product or need…"
              />
            </label>
            <div className="two-grid">
              <label>
                Source
                <select
                  value={source}
                  onChange={(event) => setSource(event.target.value)}
                >
                  <option value="">All sources</option>
                  <option value="github">GitHub</option>
                  <option value="hackernews">Hacker News</option>
                  <option value="stackexchange">Stack Exchange</option>
                </select>
              </label>
              <label>
                Niche
                <select
                  value={niche}
                  onChange={(event) => setNiche(event.target.value)}
                >
                  <option value="">All niches</option>
                  {nicheIds.map((value) => (
                    <option key={value} value={value}>
                      {value.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Published since
                <input
                  type="date"
                  value={since}
                  onChange={(event) => setSince(event.target.value)}
                />
              </label>
              <label>
                Result limit
                <select
                  value={limit}
                  onChange={(event) => setLimit(Number(event.target.value))}
                >
                  {[5, 10, 20].map((value) => (
                    <option key={value} value={value}>
                      {value} excerpts
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="row wrap">
              <Button type="submit" disabled={loading || !profile}>
                {loading ? "Searching…" : "Search corpus"}
              </Button>
              <span className="field-help">
                Searches the stored corpus through the authenticated gateway. No
                new collection is triggered.
              </span>
            </div>
            {!profile && (
              <p className="field-help">
                Save your student profile before searching.
              </p>
            )}
          </form>
        </Panel>
      )}
      {demo && (
        <Panel className="filter-panel">
          <label className="search-field">
            <Icon name="search" />
            <input
              disabled={!demo}
              aria-label="Search evidence"
              placeholder="Search evidence…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <label className="compact-label">
            Topic
            <select
              disabled={!demo}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            >
              <option value="all">All topics</option>
              {["Education", "Productivity", "Feasibility"].map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </label>
          <label className="compact-label">
            Sort
            <select
              disabled={!demo}
              value={sort}
              onChange={(e) => setSort(e.target.value)}
            >
              <option value="title">Title A–Z</option>
              <option value="id">Reference ID</option>
            </select>
          </label>
        </Panel>
      )}
      {demo ? (
        <>
          <p className="metadata">
            {items.length} synthetic references · no public-source claims or
            links
          </p>
          <div className="three-grid">
            {items.map((item) => (
              <Panel key={item.id} className="preview-evidence">
                <span className="source-label">
                  <Icon name="layers" size={16} />
                  {item.source}
                </span>
                <h3>{item.title}</h3>
                <p>{item.quote}</p>
                <div className="row between">
                  <span className="tag">{item.topic}</span>
                  <Button variant="secondary" onClick={() => setSelected(item)}>
                    Inspect reference
                  </Button>
                </div>
              </Panel>
            ))}
          </div>
          {items.length === 0 && (
            <EmptyState title="No matching demo references">
              Try another search or topic.
            </EmptyState>
          )}
        </>
      ) : loading ? (
        <Skeleton lines={5} />
      ) : error ? (
        <ErrorState error={error} />
      ) : !searched ? (
        <Panel>
          <EmptyState
            icon="layers"
            title="Follow a question back to its sources."
          >
            Search public-source excerpts already stored in the knowledge base.
            Results preserve their exact quote, source URL and citation ID.
          </EmptyState>
        </Panel>
      ) : (
        <>
          <div className="section-heading inline">
            <p>
              {results.length} excerpts for “{submittedQuery}”
            </p>
            <span className="metadata">
              Retrieval: {method.replaceAll("_", " ")}
            </span>
          </div>
          {results.some((item) => item.synthetic) && (
            <p className="callout">
              Synthetic test records are marked Demo / Mock mode. They are not
              public-source evidence.
            </p>
          )}
          <div className="two-grid">
            {results.map((item) => (
              <Panel key={item.evidence_id}>
                <EvidenceCard
                  item={item}
                  onOpen={() => setLiveSelected(item)}
                />
              </Panel>
            ))}
          </div>
          {!results.length && (
            <Panel>
              <EmptyState title="No matching excerpts">
                Try broader wording or fewer filters. No results does not prove
                that a problem or opportunity is absent.
              </EmptyState>
            </Panel>
          )}
        </>
      )}
      {liveSelected && (
        <Dialog
          title="Evidence provenance"
          onClose={() => setLiveSelected(null)}
        >
          <EvidenceCard item={liveSelected} />
          <dl className="detail-list">
            <div>
              <dt>Card ID</dt>
              <dd>
                <code>{liveSelected.card_id}</code>
              </dd>
            </div>
            <div>
              <dt>Publication date</dt>
              <dd>Not supplied in the excerpt response</dd>
            </div>
          </dl>
        </Dialog>
      )}
      {selected && (
        <Dialog title={selected.title} onClose={() => setSelected(null)}>
          <Status state="demo" />
          <blockquote className="large-quote">{selected.quote}</blockquote>
          <dl className="detail-list">
            <div>
              <dt>Reference</dt>
              <dd>{selected.id}</dd>
            </div>
            <div>
              <dt>Source</dt>
              <dd>Synthetic fixture, not collected evidence</dd>
            </div>
            <div>
              <dt>Timestamp</dt>
              <dd>Not applicable</dd>
            </div>
          </dl>
          <Button variant="secondary" disabled>
            Source link unavailable · synthetic fixture
          </Button>
        </Dialog>
      )}
    </>
  );
}
