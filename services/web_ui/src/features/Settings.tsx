import { useState } from "react";
import { useWorkspace } from "../app/Workspace";
import { useTheme, type ThemePreference } from "../design-system/Theme";
import { Button, Icon, PageHeading, Panel, Status } from "../components/ui";
import { capabilityVersion } from "../config/capabilities";

export function SettingsPage() {
  const { demo, setDemo, email, logout } = useWorkspace();
  const { preference, setPreference } = useTheme();
  const [density, setDensity] = useState(() => {
    try {
      return localStorage.getItem("idea-studio.density") || "comfortable";
    } catch {
      return "comfortable";
    }
  });
  function changeDensity(value: string) {
    setDensity(value);
    document.documentElement.dataset.density = value;
    try {
      localStorage.setItem("idea-studio.density", value);
    } catch {
      /* memory only */
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="Your workspace, your rhythm"
        title="Settings"
        description="Tune the presentation. Understand what is—and isn’t—connected."
      />
      <div className="two-grid">
        <Panel>
          <h2>Appearance</h2>
          <p className="muted">One coherent workspace, in every light.</p>
          <fieldset className="theme-options">
            <legend>Color theme</legend>
            {(["light", "dark", "system"] as ThemePreference[]).map((value) => (
              <label
                className={`theme-option ${preference === value ? "selected" : ""}`}
                key={value}
              >
                <input
                  type="radio"
                  name="theme"
                  checked={preference === value}
                  onChange={() => setPreference(value)}
                />
                <span className={`theme-swatch ${value}`} />
                <strong>{value}</strong>
              </label>
            ))}
          </fieldset>
          <label>
            Display density
            <select
              value={density}
              onChange={(e) => changeDensity(e.target.value)}
            >
              <option value="comfortable">Comfortable</option>
              <option value="compact">Compact</option>
            </select>
          </label>
          <p className="field-help">
            Theme and density preferences stay on this device. Motion follows
            your system’s reduced-motion preference.
          </p>
        </Panel>
        <Panel>
          <h2>Account & presentation mode</h2>
          <dl className="detail-list">
            <div>
              <dt>Session</dt>
              <dd>{demo ? "Synthetic preview" : email || "Signed in"}</dd>
            </div>
            <div>
              <dt>Storage</dt>
              <dd>Session in memory only</dd>
            </div>
          </dl>
          <div className="setting-row">
            <div>
              <strong>Demo / Mock mode</strong>
              <p>
                Explicit synthetic fixtures. Never activated by an API failure.
              </p>
            </div>
            <Button variant="secondary" onClick={() => setDemo(!demo)}>
              {demo ? "Leave demo" : "Enter demo"}
            </Button>
          </div>
          <Button variant="ghost" onClick={() => void logout()}>
            <Icon name="logout" />
            {demo ? "Exit preview" : "Sign out"}
          </Button>
        </Panel>
      </div>
      <Panel className="integration-matrix">
        <h2>What’s connected?</h2>
        <p className="muted">
          A feature-level view, not a blanket claim about the whole product.
        </p>
        <div
          className="table-scroll"
          tabIndex={0}
          role="region"
          aria-label="Feature integration status"
        >
          <table>
            <caption className="sr-only">
              Feature integration and ownership
            </caption>
            <thead>
              <tr>
                <th>Capability</th>
                <th>Status</th>
                <th>Next dependency</th>
                <th>Owner</th>
              </tr>
            </thead>
            <tbody>
              {[
                [
                  "Accounts & student profile",
                  "connected",
                  "Real M1/M2 APIs",
                  "Mussa",
                ],
                [
                  "Saved ideas & text versions",
                  "connected",
                  "Real storage; verdicts separate",
                  "Mussa",
                ],
                [
                  "Niche analysis & references",
                  "connected",
                  "Real M1/M7/M6 path",
                  "Mussa & Nisar",
                ],
                [
                  "Evidence search",
                  "connected",
                  "Authenticated M1/M6 corpus search",
                  "Mussa & Nisar",
                ],
                [
                  "Idea generation & debate",
                  "model",
                  "Step 5 · M8/M3 · requires original BF16 Qwen",
                  "Nisar",
                ],
                [
                  "Scoring & deterministic verdict",
                  "model",
                  "Step 5 · M9/M10/M11 · requires model readiness",
                  "Nisar & Mussa",
                ],
                [
                  "What-if & scored comparison",
                  "model",
                  "Stored evaluations and versioned re-evaluation",
                  "Mussa",
                ],
                [
                  "Claim critic, traces & approval",
                  "not_integrated",
                  "Step 6 · M12/M13",
                  "Nisar",
                ],
              ].map(([name, state, next, owner]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td>
                    {state === "model" ? (
                      <ModelAvailability />
                    ) : (
                      <Status state={state as "connected" | "not_integrated"} />
                    )}
                  </td>
                  <td>{next}</td>
                  <td>{owner}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="metadata">
          {capabilityVersion} · “Connected” means a verified integration exists.
          Individual requests can still become unavailable and show a retryable
          error.
        </p>
      </Panel>
    </>
  );
}
import { ModelAvailability } from "./LiveWorkflow";
