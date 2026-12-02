import { useEffect, useState } from "react";
import {
  NavLink,
  Navigate,
  Outlet,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { navigation } from "../config/capabilities";
import {
  AppLink,
  Button,
  DemoBanner,
  Dialog,
  Icon,
  workspaceHref,
} from "../components/ui";
import { useWorkspace } from "./Workspace";
import { useTheme } from "../design-system/Theme";

export function Brand() {
  return (
    <span className="brand">
      <span className="brand-symbol">
        <Icon name="spark" size={23} />
      </span>
      <span>
        Idea Studio<small>Evidence intelligence</small>
      </span>
    </span>
  );
}
export function Shell() {
  const { token, email, demo, logout, setDemo } = useWorkspace();
  const { preference, setPreference } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobile, setMobile] = useState(false);
  const [command, setCommand] = useState(false);
  const [query, setQuery] = useState("");
  const [information, setInformation] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommand((value) => !value);
      }
    };
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);
  if (!token && !demo)
    return (
      <Navigate to="/auth/login" state={{ from: location.pathname }} replace />
    );
  const all = [
    ...navigation.flatMap((section) => section.items),
    { path: "/profile", label: "Student profile", icon: "user" },
    { path: "/app/settings", label: "Settings", icon: "settings" },
  ];
  const current =
    all.find((item) => item.path === location.pathname)?.label ||
    (location.pathname.startsWith("/app/verdicts")
      ? "Verdict review"
      : location.pathname === "/app/what-if"
        ? "What-if workspace"
        : location.pathname === "/app/challenges"
          ? "Claim challenge"
          : location.pathname === "/onboarding"
            ? "Build your profile"
            : "Workspace");
  const sidebar = (
    <>
      <AppLink to="/app" className="brand-link">
        <Brand />
      </AppLink>
      <div className="workspace-label">
        <span className="workspace-avatar">
          {demo ? "D" : (email[0] || "S").toUpperCase()}
        </span>
        <div>
          <strong>{demo ? "Demo workspace" : "Student workspace"}</strong>
          <span>
            {demo ? "Synthetic · ui-preview.v1" : "Personal research space"}
          </span>
        </div>
      </div>
      <nav aria-label="Main navigation">
        {navigation.map((section) => (
          <div className="nav-section" key={section.section}>
            <p>{section.section}</p>
            {section.items.map((item) => (
              <NavLink
                end={item.path === "/app"}
                to={item.path + (demo ? "?mode=demo" : "")}
                className={({ isActive }) =>
                  `nav-link ${isActive ? "active" : ""}`
                }
                title={collapsed ? item.label : undefined}
                key={item.path}
                onClick={() => setMobile(false)}
              >
                <Icon name={item.icon} />
                <span>{item.label}</span>
                {["/app/discover", "/app/validate"].includes(item.path) && (
                  <small>Preview</small>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <NavLink
          className="nav-link"
          to={"/profile" + (demo ? "?mode=demo" : "")}
          onClick={() => setMobile(false)}
        >
          <Icon name="user" />
          <span>Student profile</span>
        </NavLink>
        <NavLink
          className="nav-link"
          to={"/app/settings" + (demo ? "?mode=demo" : "")}
          onClick={() => setMobile(false)}
        >
          <Icon name="settings" />
          <span>Settings</span>
        </NavLink>
        <div className="sidebar-note">
          <Icon name="shield" size={18} />
          <p>
            Evidence before conviction.
            <br />
            <span>Keep uncertainty in view.</span>
          </p>
        </div>
      </div>
    </>
  );
  return (
    <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <aside className="sidebar">{sidebar}</aside>
      <div className="app-main">
        <header className="topbar">
          <div className="row">
            <Button
              variant="ghost"
              className="mobile-only"
              aria-label="Open navigation"
              onClick={() => setMobile(true)}
            >
              <Icon name="menu" />
            </Button>
            <Button
              variant="ghost"
              className="desktop-only collapse-button"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setCollapsed(!collapsed)}
            >
              <Icon name="menu" />
            </Button>
            <div className="breadcrumbs">
              <span>Workspace</span>
              <Icon name="chevron" size={14} />
              <strong>{current}</strong>
            </div>
          </div>
          <div className="row topbar-actions">
            <Button
              variant="ghost"
              className="command-trigger"
              onClick={() => {
                setQuery("");
                setCommand(true);
              }}
              aria-label="Find a page"
            >
              <Icon name="search" />
              <span>Find a page</span>
              <kbd>Ctrl K</kbd>
            </Button>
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
              <Icon name={preference === "light" ? "moon" : "sun"} />
            </Button>
            <Button
              variant="ghost"
              aria-label="Integration information"
              onClick={() => setInformation(true)}
            >
              <Icon name="info" />
            </Button>
            <Button
              variant="ghost"
              aria-label={demo ? "Exit demo" : "Sign out"}
              onClick={() => void logout()}
            >
              <span className="avatar-small">
                {demo ? "D" : (email[0] || "S").toUpperCase()}
              </span>
              <Icon name="logout" size={17} />
            </Button>
          </div>
        </header>
        {demo && (
          <div className="shell-demo">
            <DemoBanner />
            <Button variant="ghost" onClick={() => setDemo(false)}>
              Exit demo
            </Button>
          </div>
        )}
        <main id="main-content" tabIndex={-1} className="content">
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>
            Idea Studio <span className="muted">/</span> CS4032 project
            workspace
          </span>
          <span>Evidence-linked. Uncertainty-aware.</span>
        </footer>
      </div>
      {mobile && (
        <Dialog title="Workspace navigation" onClose={() => setMobile(false)}>
          <div className="mobile-nav">{sidebar}</div>
        </Dialog>
      )}
      {command && (
        <Dialog title="Find a page" onClose={() => setCommand(false)}>
          <label className="search-field">
            <Icon name="search" />
            <input
              autoFocus
              aria-label="Search pages"
              placeholder="Search your workspace…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div className="command-results">
            {all
              .filter((item) =>
                item.label.toLowerCase().includes(query.toLowerCase()),
              )
              .map((item) => (
                <button
                  key={item.path}
                  onClick={() => {
                    setCommand(false);
                    navigate(workspaceHref(item.path, demo));
                  }}
                >
                  <Icon name={item.icon} />
                  {item.label}
                  <Icon name="chevron" size={16} />
                </button>
              ))}
            {all.every(
              (item) => !item.label.toLowerCase().includes(query.toLowerCase()),
            ) && <p>No matching pages.</p>}
          </div>
        </Dialog>
      )}
      {information && (
        <Dialog
          title="A workspace with honest boundaries"
          onClose={() => setInformation(false)}
        >
          <p>
            Accounts, profiles, saved drafts and niche analysis use real gateway
            APIs. Evidence search uses the authenticated public gateway.
          </p>
          <div className="callout">
            Generation, verdicts, challenges and live agent telemetry will
            connect in later steps. Preview data is always labeled and never
            starts a real evaluation.
          </div>
          <Button
            variant="secondary"
            onClick={() => {
              setInformation(false);
              navigate(workspaceHref("/app/settings", demo));
            }}
          >
            View integration status
          </Button>
        </Dialog>
      )}
    </div>
  );
}
