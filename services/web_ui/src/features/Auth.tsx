import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Brand } from "../app/Shell";
import { useWorkspace } from "../app/Workspace";
import { Button, ErrorState, Icon, Status } from "../components/ui";
import { request, ApiError } from "../services/api";
import { userSchema } from "../services/contracts";

export function Auth({ register = false }: { register?: boolean }) {
  const workspace = useWorkspace();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [passwordError, setPasswordError] = useState("");
  if (workspace.token)
    return <Navigate to={workspace.profile ? "/app" : "/onboarding"} replace />;
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setPasswordError("");
    if (workspace.demo) {
      setError(new ApiError("demo_only"));
      return;
    }
    if (register && !/[^\p{L}\p{N}\s]/u.test(password)) {
      setPasswordError("Include a special character such as $, @, # or &.");
      return;
    }
    setBusy(true);
    try {
      if (register) {
        await request("/auth/register", userSchema, {
          method: "POST",
          demo: workspace.demo,
          data: { email, password },
        });
        workspace.setNotice(
          "Account created. Sign in to start your workspace.",
        );
        setPassword("");
        navigate("/auth/login");
      } else {
        const hasProfile = await workspace.login(email, password);
        workspace.setNotice("");
        setPassword("");
        navigate(hasProfile ? "/app" : "/onboarding");
      }
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-layout">
      <section className="auth-story">
        <Link to="/" aria-label="Idea Studio home">
          <Brand />
        </Link>
        <div>
          <p className="eyebrow">Built for considered decisions</p>
          <h1>
            Your next chapter
            <br />
            starts with
            <br />
            <em>curiosity.</em>
          </h1>
          <p>
            A personal workspace for evidence, ideas and the questions that make
            them better.
          </p>
          <div className="auth-principles">
            <span>
              <Icon name="layers" /> Traceable sources
            </span>
            <span>
              <Icon name="user" /> Your constraints
            </span>
            <span>
              <Icon name="shield" /> Honest uncertainty
            </span>
          </div>
        </div>
        <p className="metadata">Idea Generator with Go / No-Go · CS4032</p>
      </section>
      <section className="auth-form-wrap">
        <div className="auth-form">
          <Status
            state={
              workspace.demo ? "demo" : error ? "unavailable" : "connected"
            }
          />
          {workspace.demo && (
            <p className="callout">
              Account actions are disabled in demo mode.{" "}
              <Link to="/">Return to the product overview</Link> to leave
              preview.
            </p>
          )}
          <h2>{register ? "Create your workspace" : "Welcome back."}</h2>
          <p className="muted">
            {register
              ? "A little context. A much clearer direction."
              : "Pick up where your curiosity left off."}
          </p>
          {workspace.notice && (
            <div className="callout" role="status">
              {workspace.notice}
            </div>
          )}
          <form onSubmit={submit}>
            <label>
              Email address
              <input
                name="email"
                type="email"
                autoComplete="email"
                maxLength={254}
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@university.edu"
              />
            </label>
            <label>
              Password
              <div className="password-control">
                <input
                  name="password"
                  aria-label="Password"
                  type={visible ? "text" : "password"}
                  autoComplete={register ? "new-password" : "current-password"}
                  required
                  minLength={8}
                  maxLength={128}
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    setPasswordError("");
                  }}
                  aria-invalid={!!passwordError}
                  aria-describedby={
                    passwordError
                      ? "password-help password-error"
                      : "password-help"
                  }
                />
                <button
                  type="button"
                  aria-label={visible ? "Hide password" : "Show password"}
                  onClick={() => setVisible(!visible)}
                >
                  <Icon name="eye" />
                </button>
              </div>
              <span id="password-help" className="field-help">
                {register
                  ? "Use 8–128 characters, including a special character such as $, @, # or &."
                  : "Use your existing password (8–128 characters)."}{" "}
                Passwords are case-sensitive.
              </span>
            </label>
            {passwordError ? (
              <p role="alert" className="field-error" id="password-error">
                {passwordError}
              </p>
            ) : (
              error != null && <ErrorState error={error} />
            )}
            <Button
              className="full-width"
              type="submit"
              disabled={busy || workspace.demo}
            >
              {busy ? "Please wait…" : register ? "Create account" : "Sign in"}
            </Button>
          </form>
          <p className="auth-switch">
            {register ? "Already have an account?" : "New here?"}{" "}
            <Link to={register ? "/auth/login" : "/auth/register"}>
              {register ? "Sign in" : "Create an account"}
            </Link>
          </p>
          <div className="auth-session-note">
            <Icon name="lock" size={16} />
            <span>
              Your session stays in memory. Refreshing this page requires
              signing in again.
            </span>
          </div>
          <Link className="text-link" to="/">
            Back to product overview
          </Link>
        </div>
      </section>
    </main>
  );
}
