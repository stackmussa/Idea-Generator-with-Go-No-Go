import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useWorkspace } from "../app/Workspace";
import { demoProfile } from "../fixtures/preview";
import {
  profileInput,
  profileSchema,
  type ProfileInput,
} from "../services/contracts";
import {
  Button,
  ErrorState,
  Icon,
  PageHeading,
  Panel,
  Status,
} from "../components/ui";

export function ProfilePage({ onboarding = false }: { onboarding?: boolean }) {
  const workspace = useWorkspace();
  const navigate = useNavigate();
  const current = workspace.demo ? demoProfile : workspace.profile;
  const [form, setForm] = useState<ProfileInput>(() =>
    current
      ? profileInput.parse({
          skills: current.skills,
          interests: current.interests,
          hours_per_week: current.hours_per_week,
          weeks_available: current.weeks_available,
          team_size: current.team_size,
          compute: current.compute,
          goal: current.goal,
        })
      : {
          skills: [],
          interests: [],
          hours_per_week: 10,
          weeks_available: 12,
          team_size: 1,
          compute: "laptop",
          goal: "course_project",
        },
  );
  const [skills, setSkills] = useState(form.skills.join(", "));
  const [interests, setInterests] = useState(form.interests.join(", "));
  const [error, setError] = useState<unknown>(null);
  const [validation, setValidation] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const update = <K extends keyof ProfileInput>(
    key: K,
    value: ProfileInput[K],
  ) => {
    setForm((old) => ({ ...old, [key]: value }));
    setSaved(false);
  };
  async function submit(event: FormEvent) {
    event.preventDefault();
    setValidation("");
    setError(null);
    setSaved(false);
    const split = (value: string) =>
      value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    const checked = profileInput.safeParse({
      ...form,
      skills: split(skills),
      interests: split(interests),
    });
    if (!checked.success) {
      setValidation(
        checked.error.issues
          .map((issue) => `${issue.path.join(" ")}: ${issue.message}`)
          .join(" "),
      );
      return;
    }
    if (workspace.demo) {
      setSaved(true);
      return;
    }
    setBusy(true);
    try {
      const result = await workspace.call("/profile", profileSchema, {
        method: "PUT",
        data: checked.data,
      });
      workspace.setProfile(result);
      setSaved(true);
      if (onboarding) navigate("/app");
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow={onboarding ? "Welcome to your workspace" : "Your foundation"}
        title={onboarding ? "Make it yours." : "Student profile"}
        description="A good project should fit your skills, time and ambitions."
      >
        <Status
          state={workspace.demo ? "demo" : error ? "unavailable" : "connected"}
        />
      </PageHeading>
      <div className="profile-layout">
        <Panel>
          <div className="panel-heading">
            <h2>Your project context</h2>
            {current && (
              <span className="metadata">
                Profile v{current.profile_version}
              </span>
            )}
          </div>
          <form
            onSubmit={submit}
            className="form-stack"
            aria-describedby={validation ? "profile-validation" : undefined}
          >
            <label>
              Skills
              <input
                value={skills}
                maxLength={3300}
                onChange={(e) => {
                  setSkills(e.target.value);
                  setSaved(false);
                }}
                placeholder="Python, React, user research"
                aria-describedby="skills-help"
              />
              <span className="field-help" id="skills-help">
                Comma-separated, up to 50 unique skills. Starting fresh? Leave
                this empty.
              </span>
            </label>
            <label>
              Interests
              <input
                value={interests}
                maxLength={2000}
                onChange={(e) => setInterests(e.target.value)}
                placeholder="Education, productivity, climate"
              />
              <span className="field-help">Up to 30 unique interests.</span>
            </label>
            <div className="two-grid">
              <label>
                Hours per week
                <input
                  type="number"
                  min="0"
                  max="168"
                  step="0.5"
                  required
                  value={
                    Number.isNaN(form.hours_per_week) ? "" : form.hours_per_week
                  }
                  onChange={(e) =>
                    update("hours_per_week", e.target.valueAsNumber)
                  }
                />
              </label>
              <label>
                Weeks available
                <input
                  type="number"
                  min="1"
                  max="104"
                  required
                  value={
                    Number.isNaN(form.weeks_available)
                      ? ""
                      : form.weeks_available
                  }
                  onChange={(e) =>
                    update("weeks_available", e.target.valueAsNumber)
                  }
                />
              </label>
            </div>
            <div className="two-grid">
              <label>
                Team size
                <input
                  type="number"
                  min="1"
                  max="100"
                  required
                  value={Number.isNaN(form.team_size) ? "" : form.team_size}
                  onChange={(e) => update("team_size", e.target.valueAsNumber)}
                />
              </label>
              <label>
                Compute
                <select
                  value={form.compute}
                  onChange={(e) =>
                    update("compute", e.target.value as ProfileInput["compute"])
                  }
                >
                  <option value="laptop">Laptop</option>
                  <option value="free_gpu">Free GPU access</option>
                  <option value="paid">Paid compute</option>
                </select>
              </label>
            </div>
            <label>
              Primary goal
              <select
                value={form.goal}
                onChange={(e) =>
                  update("goal", e.target.value as ProfileInput["goal"])
                }
              >
                <option value="course_project">Course project</option>
                <option value="portfolio">Portfolio</option>
                <option value="startup">Startup</option>
              </select>
            </label>
            {validation && (
              <p className="field-error" role="alert" id="profile-validation">
                {validation}
              </p>
            )}
            {error != null && <ErrorState error={error} />}
            <div className="form-actions">
              <Button type="submit" disabled={busy}>
                {busy
                  ? "Saving…"
                  : workspace.demo
                    ? "Preview save"
                    : onboarding
                      ? "Save & open workspace"
                      : "Save profile"}
              </Button>
              {saved && (
                <span className="success-text" role="status">
                  <Icon name="check" size={16} />
                  {workspace.demo
                    ? "Demo form checked. No profile was saved."
                    : "Profile saved."}
                </span>
              )}
            </div>
          </form>
        </Panel>
        <aside className="profile-aside">
          <Panel className="fit-panel">
            <span className="feature-icon">
              <Icon name="user" size={25} />
            </span>
            <p className="eyebrow">Your planning snapshot</p>
            <h2>
              {Number.isFinite(form.hours_per_week * form.weeks_available)
                ? form.hours_per_week * form.weeks_available
                : "—"}{" "}
              <span>hours</span>
            </h2>
            <p>
              Across {form.weeks_available || "—"} weeks, per person. This is
              your planning context, not an automated feasibility verdict.
            </p>
            <dl>
              <div>
                <dt>Team</dt>
                <dd>
                  {form.team_size || "—"}{" "}
                  {form.team_size === 1 ? "person" : "people"}
                </dd>
              </div>
              <div>
                <dt>Goal</dt>
                <dd>{form.goal.replace("_", " ")}</dd>
              </div>
              <div>
                <dt>Compute</dt>
                <dd>{form.compute.replace("_", " ")}</dd>
              </div>
            </dl>
          </Panel>
          <div className="quiet-note">
            <Icon name="info" />
            <p>
              These inputs will guide recommendations when the Step 5 workflows
              connect. You can change them any time.
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
