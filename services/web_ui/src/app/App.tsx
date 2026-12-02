import { Component, useEffect, type ErrorInfo, type ReactNode } from "react";
import {
  BrowserRouter,
  Link,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { WorkspaceProvider } from "./Workspace";
import { Shell } from "./Shell";
import { ThemeProvider } from "../design-system/Theme";
import { Landing } from "../features/Landing";
import { Auth } from "../features/Auth";
import { ProfilePage } from "../features/Profile";
import { Dashboard } from "../features/Dashboard";
import { NichesPage } from "../features/Niches";
import { EvidencePage } from "../features/Evidence";
import { DiscoverPage, ValidatePage } from "../features/Workflows";
import { VerdictPage, WhatIfPage, ChallengePage } from "../features/Verdict";
import { HistoryPage, ComparePage } from "../features/History";
import { ActivityPage } from "../features/Activity";
import { SettingsPage } from "../features/Settings";
import { RunPage } from "../features/LiveWorkflow";
import { AppLink, Icon } from "../components/ui";

class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(_error: Error, _info: ErrorInfo) {
    /* Do not log potentially sensitive component state. */
  }
  render() {
    return this.state.failed ? (
      <main className="standalone-state">
        <Icon name="info" size={40} />
        <h1>The workspace couldn’t render.</h1>
        <p>
          Refresh the page to start a new session. Your saved server-side drafts
          are unaffected.
        </p>
        <a className="button primary" href="/">
          Return to overview
        </a>
      </main>
    ) : (
      this.props.children
    );
  }
}
function Missing({ forbidden = false }: { forbidden?: boolean }) {
  return (
    <section className="standalone-state">
      <span className="empty-icon">
        <Icon name={forbidden ? "lock" : "search"} size={32} />
      </span>
      <p className="eyebrow">
        {forbidden ? "Access unavailable" : "404 · A different direction"}
      </p>
      <h1>
        {forbidden
          ? "This space isn’t available."
          : "This page isn’t on the map."}
      </h1>
      <p>
        {forbidden
          ? "Sign in with the account that owns this record."
          : "Check the address or head back to your workspace."}
      </p>
      <AppLink className="button primary" to="/app">
        Open workspace
      </AppLink>
      <Link className="text-link block" to="/">
        Product overview
      </Link>
    </section>
  );
}
function RouteReset() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
    document
      .querySelector<HTMLElement>("#main-content")
      ?.focus({ preventScroll: true });
  }, [pathname]);
  return null;
}
export function App() {
  return (
    <Boundary>
      <ThemeProvider>
        <BrowserRouter>
          <RouteReset />
          <WorkspaceProvider>
            <Routes>
              <Route path="/" element={<Landing />} />
              <Route path="/auth/login" element={<Auth />} />
              <Route path="/auth/register" element={<Auth register />} />
              <Route path="/forbidden" element={<Missing forbidden />} />
              <Route element={<Shell />}>
                <Route path="/app" element={<Dashboard />} />
                <Route path="/profile" element={<ProfilePage />} />
                <Route
                  path="/onboarding"
                  element={<ProfilePage onboarding />}
                />
                <Route path="/app/niches" element={<NichesPage />} />
                <Route path="/app/evidence" element={<EvidencePage />} />
                <Route path="/app/discover" element={<DiscoverPage />} />
                <Route path="/app/validate" element={<ValidatePage />} />
                <Route path="/app/runs/:id" element={<RunPage />} />
                <Route path="/app/verdicts/:id" element={<VerdictPage />} />
                <Route path="/app/what-if" element={<WhatIfPage />} />
                <Route path="/app/challenges" element={<ChallengePage />} />
                <Route path="/app/history" element={<HistoryPage />} />
                <Route path="/app/compare" element={<ComparePage />} />
                <Route path="/app/activity" element={<ActivityPage />} />
                <Route path="/app/settings" element={<SettingsPage />} />
                <Route path="/app/*" element={<Missing />} />
              </Route>
              <Route path="*" element={<Missing />} />
            </Routes>
          </WorkspaceProvider>
        </BrowserRouter>
      </ThemeProvider>
    </Boundary>
  );
}
