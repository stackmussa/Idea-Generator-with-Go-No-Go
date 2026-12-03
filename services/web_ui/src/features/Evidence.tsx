import { useState } from "react";
import { useWorkspace } from "../app/Workspace";
import { demoEvidence } from "../fixtures/preview";
import { future } from "../config/capabilities";
import {
  Button,
  Dialog,
  EmptyState,
  Icon,
  NotIntegrated,
  PageHeading,
  Panel,
  Status,
} from "../components/ui";

export function EvidencePage() {
  const { demo, setDemo } = useWorkspace();
  const [query, setQuery] = useState("");
  const [topic, setTopic] = useState("all");
  const [sort, setSort] = useState("title");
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
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      {!demo && (
        <NotIntegrated
          dependency={future.evidence.dependency}
          step={4}
          onPreview={() => setDemo(true)}
        />
      )}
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
      ) : (
        <Panel>
          <EmptyState
            icon="layers"
            title="Search is waiting for its gateway route."
          >
            The internal M6 search service exists, but direct browser access is
            not approved. Real source references remain available inside the
            connected niche explorer.
          </EmptyState>
        </Panel>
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
