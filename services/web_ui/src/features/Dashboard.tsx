import { useEffect, useState } from "react";
import { useWorkspace } from "../app/Workspace";
import { demoIdeas, demoProfile } from "../fixtures/preview";
import {
  AppLink,
  EmptyState,
  ErrorState,
  Icon,
  Metric,
  PageHeading,
  Panel,
  Skeleton,
  Status,
  formatDate,
} from "../components/ui";
import { request } from "../services/api";
import { healthSchema } from "../services/contracts";

export function Dashboard() {
  const { demo, profile, ideas, analysis, loadIdeas } = useWorkspace();
  const [loading, setLoading] = useState(!demo);
  const [error, setError] = useState<unknown>(null);
  const [ready, setReady] = useState<boolean | null>(null);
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
    Promise.all([
      request("/health", healthSchema),
      request("/ready", healthSchema),
    ])
      .then(() => {
        if (active) setReady(true);
      })
      .catch(() => {
        if (active) setReady(false);
      });
    return () => {
      active = false;
    };
  }, [demo, loadIdeas]);
  const student = demo ? demoProfile : profile;
  return (
    <>
      <PageHeading
        eyebrow="Your research workspace"
        title="A little curiosity. A clearer direction."
        description="Explore what’s possible—and what the evidence can actually support."
      >
        <span className="workspace-tag">
          <Icon name="spark" size={16} />
          Evidence-first workspace
        </span>
      </PageHeading>
      <section className="dashboard-hero">
        <div>
          <p className="eyebrow">Your next project starts here</p>
          <h2>
            Find the question
            <br />
            worth building <em>around.</em>
          </h2>
          <p>
            Start with a niche, bring your own idea, or refine the context that
            makes a project yours.
          </p>
          <div className="row wrap">
            <AppLink className="button primary" to="/app/niches">
              <Icon name="chart" />
              Explore niches
            </AppLink>
            <AppLink className="button secondary" to="/app/validate">
              Bring an idea
            </AppLink>
          </div>
        </div>
        <div className="hero-map" aria-hidden="true">
          <div className="map-line l1" />
          <div className="map-line l2" />
          <div className="map-line l3" />
          <div className="map-chip mc1">
            <Icon name="layers" />
            Evidence
          </div>
          <div className="map-chip mc2">
            <Icon name="user" />
            Your context
          </div>
          <div className="map-center">
            <Icon name="spark" size={36} />
          </div>
          <div className="map-chip mc3">
            <Icon name="chart" />A direction
          </div>
          <div className="map-caption">Connect the dots. Keep the sources.</div>
        </div>
      </section>
      <div className="three-grid metrics">
        <Metric
          icon="user"
          label="Profile readiness"
          value={student ? "Ready" : "Start here"}
          detail={
            student
              ? `${student.hours_per_week} hours/week · ${student.team_size} ${student.team_size === 1 ? "person" : "people"}`
              : "Give your workspace a little context."
          }
        />
        <Metric
          icon="book"
          label="Saved ideas"
          value={demo ? demoIdeas.length : loading ? "—" : ideas.length}
          detail={
            demo
              ? "Synthetic examples only"
              : "Your latest loaded drafts · up to 100"
          }
        />
        <Metric
          icon="layers"
          label="Evidence map"
          value={
            demo
              ? "Preview"
              : analysis
                ? analysis.total_cards.toLocaleString()
                : "On request"
          }
          detail={
            analysis && !demo
              ? "Real cards in your latest niche analysis"
              : "Open niches to inspect the current corpus."
          }
        />
      </div>
      <div className="dashboard-columns">
        <Panel>
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Your notebook</p>
              <h2>Recent ideas</h2>
            </div>
            <AppLink to="/app/history" className="text-link">
              View history
            </AppLink>
          </div>
          {loading && !demo ? (
            <Skeleton />
          ) : error && !demo ? (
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
          ) : demo ? (
            demoIdeas.map((idea) => (
              <AppLink
                key={idea.id}
                to={`/app/verdicts/${idea.id}`}
                className="idea-list-item"
              >
                <span className="list-icon">
                  <Icon name="spark" />
                </span>
                <div>
                  <h3>{idea.title}</h3>
                  <p>{idea.category} · Synthetic example</p>
                </div>
                <Icon name="chevron" size={17} />
              </AppLink>
            ))
          ) : ideas.length ? (
            ideas.slice(0, 4).map((idea) => (
              <AppLink
                key={idea.id}
                to={`/app/history?idea=${idea.id}`}
                className="idea-list-item"
              >
                <span className="list-icon">
                  <Icon name="book" />
                </span>
                <div>
                  <h3>{idea.title}</h3>
                  <p>Saved draft · {formatDate(idea.created_at)}</p>
                </div>
                <Icon name="chevron" size={17} />
              </AppLink>
            ))
          ) : (
            <EmptyState
              icon="book"
              title="A clean page, full of possibility."
              action={
                <AppLink className="button secondary" to="/app/validate">
                  Write your first idea
                </AppLink>
              }
            >
              Saved ideas will appear here. An empty notebook is a perfectly
              good place to start.
            </EmptyState>
          )}
        </Panel>
        <div className="stack">
          <Panel className="next-step">
            <div className="panel-heading">
              <h2>A useful next step</h2>
              <Icon name="spark" />
            </div>
            <h3>
              {student
                ? "Look beyond the first idea."
                : "Start with your own context."}
            </h3>
            <p>
              {student
                ? "Explore niche observations and inspect the public references behind them. A trend label is context, not a verdict."
                : "Add your skills, time and interests before exploring a project direction."}
            </p>
            <AppLink
              className="text-link"
              to={student ? "/app/niches" : "/profile"}
            >
              {student ? "Open the niche explorer" : "Complete your profile"}
            </AppLink>
          </Panel>
          <Panel>
            <div className="panel-heading">
              <h2>Integration status</h2>
              <Icon name="shield" />
            </div>
            <div className="integration-row">
              <span>Gateway & accounts</span>
              <Status
                state={
                  demo ? "demo" : ready === false ? "unavailable" : "connected"
                }
              />
            </div>
            <div className="integration-row">
              <span>Niche analysis</span>
              <Status state={demo ? "demo" : "connected"} />
            </div>
            <div className="integration-row">
              <span>AI verdict engine</span>
              <ModelAvailability />
            </div>
            <p className="metadata">
              {demo
                ? "All sample values are synthetic."
                : ready === null
                  ? "Checking gateway availability…"
                  : ready
                    ? "Gateway and profile readiness verified."
                    : "Gateway/profile readiness check failed."}
            </p>
          </Panel>
        </div>
      </div>
      <div className="journey-strip">
        <span className="feature-icon">
          <Icon name="shield" />
        </span>
        <div>
          <strong>Good decisions leave a trail.</strong>
          <p>
            Sources, uncertainty and clear integration states stay visible
            throughout your workspace.
          </p>
        </div>
        <AppLink to="/app/settings" className="text-link">
          What’s connected?
        </AppLink>
      </div>
    </>
  );
}
import { ModelAvailability } from "./LiveWorkflow";
