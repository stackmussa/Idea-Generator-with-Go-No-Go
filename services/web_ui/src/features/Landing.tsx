import { Link } from "react-router-dom";
import { Brand } from "../app/Shell";
import { Button, Icon } from "../components/ui";
import { useTheme } from "../design-system/Theme";

export function Landing() {
  const { setPreference } = useTheme();
  return (
    <div className="landing">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="landing-nav">
        <Link to="/" aria-label="Idea Studio home">
          <Brand />
        </Link>
        <nav aria-label="Public navigation">
          <a href="#approach">The approach</a>
          <Link to="/app?mode=demo">Explore demo</Link>
          <Button
            variant="ghost"
            aria-label="Toggle light and dark theme"
            onClick={() =>
              setPreference(
                document.documentElement.dataset.theme === "dark"
                  ? "light"
                  : "dark",
              )
            }
          >
            <Icon name="sun" />
          </Button>
          <Link className="button secondary" to="/auth/login">
            Sign in
          </Link>
        </nav>
      </header>
      <main id="main-content">
        <section className="landing-hero">
          <div className="hero-copy">
            <p className="eyebrow">
              <span className="tiny-diamond" /> A clearer starting point
            </p>
            <h1>
              Good ideas deserve
              <br />
              better <em>questions.</em>
            </h1>
            <p>
              Explore the evidence. Understand the trade-offs. Find a project
              worth your time—with a workspace built around you.
            </p>
            <div className="row wrap">
              <Link className="button primary large" to="/auth/register">
                Create your workspace
              </Link>
              <Link className="button secondary large" to="/app?mode=demo">
                <Icon name="eye" />
                Explore a labeled demo
              </Link>
            </div>
            <p className="hero-fineprint">
              For student builders. Powered by evidence, guided by curiosity.
            </p>
          </div>
          <div
            className="landing-visual"
            aria-label="Illustrative evidence-to-decision workflow"
          >
            <div className="orbit orbit-a" />
            <div className="orbit orbit-b" />
            <div className="orbital-node node-a">
              <Icon name="layers" />
              <span>Public evidence</span>
              <small>Sources you can trace</small>
            </div>
            <div className="orbital-core">
              <Icon name="spark" size={38} />
              <strong>Your next direction</strong>
              <span>Evidence intelligence</span>
            </div>
            <div className="orbital-node node-b">
              <Icon name="chart" />
              <span>Patterns & niches</span>
              <small>Context before conclusions</small>
            </div>
            <div className="orbital-label">
              <span>Evidence</span>
              <span>Analysis</span>
              <span>Decision</span>
            </div>
            <div className="visual-caption">
              Product journey illustration · evaluation features are not
              integrated yet
            </div>
          </div>
        </section>
        <section className="approach" id="approach">
          <div className="section-heading">
            <p className="eyebrow">Research with intention</p>
            <h2>
              Less guesswork.
              <br />
              More reasons to move forward.
            </h2>
            <p>
              A thoughtful path from an initial question to a defensible
              decision.
            </p>
          </div>
          <div className="three-grid">
            {[
              {
                icon: "layers",
                title: "Start with the source",
                text: "Explore named niches and public references. Inspect what an observation actually supports.",
              },
              {
                icon: "user",
                title: "Make it personal",
                text: "Keep your skills, schedule and resources at the center of your project workspace.",
              },
              {
                icon: "shield",
                title: "Leave room for uncertainty",
                text: "Missing evidence stays visible. Future evaluation screens distinguish scores, confidence and stability.",
              },
            ].map((item) => (
              <article className="feature-card" key={item.title}>
                <span className="feature-icon">
                  <Icon name={item.icon} size={26} />
                </span>
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="landing-journeys">
          <article>
            <span className="eyebrow">Discover</span>
            <h2>
              Start with a space
              <br />
              you care about.
            </h2>
            <p>
              Explore niches now. Profile-fit ideas, agent debate and ranked
              recommendations are designed for the next integration stage.
            </p>
            <Link className="text-link" to="/app/discover?mode=demo">
              Preview Discover
            </Link>
            <span className="metadata">Demo / Mock mode</span>
          </article>
          <article>
            <span className="eyebrow">Validate</span>
            <h2>
              Bring an idea.
              <br />
              Question it well.
            </h2>
            <p>
              Save your own draft now. Evidence-backed scoring and deterministic
              GO / NO-GO verdicts will connect in Step 5.
            </p>
            <Link className="text-link" to="/app/validate?mode=demo">
              Preview Validate
            </Link>
            <span className="metadata">Demo / Mock mode</span>
          </article>
        </section>
        <section className="landing-cta">
          <Icon name="spark" size={30} />
          <h2>Give your curiosity a workspace.</h2>
          <p>
            Start with your profile. Build your next direction on something you
            can inspect.
          </p>
          <Link to="/auth/register" className="button primary large">
            Get started
          </Link>
        </section>
      </main>
      <footer className="landing-footer">
        <Brand />
        <p>Idea Generator with Go / No-Go · CS4032</p>
        <span>By Mussa Raza & Nisar Ahmad</span>
      </footer>
    </div>
  );
}
