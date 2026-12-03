import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import {
  readySchema,
  runSchema,
  type ProductRun,
} from "../src/services/product-contracts";

let disposableEmail = "";
test.afterEach(async ({ page }) => {
  await page
    .locator('input[type="password"]')
    .fill("", { timeout: 1000 })
    .catch(() => {});
  if (!disposableEmail) return;
  const root = resolve("../..");
  const localPython = resolve(root, ".venv/Scripts/python.exe");
  const python =
    process.env.UI_TEST_PYTHON ||
    (existsSync(localPython) ? localPython : "python");
  try {
    execFileSync(
      python,
      [
        "-c",
        `
import os, re, sys
from pathlib import Path
from sqlalchemy import create_engine, delete, select
from services.profile.models import User, Profile, Idea, IdeaVersion
from services.profile.config import Settings
email = sys.argv[1]
assert re.fullmatch(r'ui-e2e-[a-f0-9-]{36}@example.com', email)
env_path = Path(os.environ.get('UI_ENV_FILE', '.env'))
for line in env_path.read_text().splitlines() if env_path.exists() else []:
    key, separator, value = line.partition('=')
    if separator and key in ('POSTGRES_PASSWORD', 'POSTGRES_USER', 'POSTGRES_DB'):
        os.environ.setdefault(key, value.strip().strip(chr(34)).strip(chr(39)))
os.environ['POSTGRES_HOST'] = '127.0.0.1'
engine = create_engine(os.environ.get('TEST_DATABASE_URL') or Settings.from_env().database_url)
with engine.begin() as db:
    user_id = db.execute(select(User.id).where(User.email == email)).scalar_one_or_none()
    if user_id:
        ids = select(Idea.id).where(Idea.user_id == user_id)
        db.execute(delete(IdeaVersion).where(IdeaVersion.idea_id.in_(ids)))
        db.execute(delete(Idea).where(Idea.user_id == user_id))
        db.execute(delete(Profile).where(Profile.user_id == user_id))
        db.execute(delete(User).where(User.id == user_id))
engine.dispose()
`,
        disposableEmail,
      ],
      { cwd: root, stdio: "pipe", timeout: 15000 },
    );
  } catch {
    throw new Error(
      "Could not clean the disposable UI test account. Check local test database configuration; no database details are logged.",
    );
  } finally {
    disposableEmail = "";
  }
});

const routes = [
  "/app",
  "/profile",
  "/onboarding",
  "/app/niches",
  "/app/evidence",
  "/app/discover",
  "/app/validate",
  "/app/verdicts/demo-study",
  "/app/what-if",
  "/app/challenges",
  "/app/history",
  "/app/compare",
  "/app/activity",
  "/app/settings",
];
const artifacts = "../../output/step4/screenshots";
test("all screens are accessible in both themes and at all required widths", async ({
  page,
}) => {
  test.setTimeout(240000);
  const errors: string[] = [];
  const apiCalls: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => {
    if (new URL(request.url()).pathname.startsWith("/api/"))
      apiCalls.push(request.method());
  });
  await mkdir(artifacts, { recursive: true });
  for (const theme of ["dark", "light"]) {
    await page.goto("/");
    await page.evaluate(
      (value) => localStorage.setItem("idea-studio.theme", value),
      theme,
    );
    for (const width of [360, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of [
        "/",
        "/auth/login",
        "/auth/register",
        ...routes,
        "/missing-page",
      ]) {
        await page.goto(
          route +
            (route.startsWith("/app") ||
            route === "/profile" ||
            route === "/onboarding"
              ? "?mode=demo"
              : ""),
        );
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await expect(page.locator("body")).not.toContainText(
          "workspace couldn’t render",
        );
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - window.innerWidth,
        );
        expect(
          overflow,
          `${theme}/${width}${route}: horizontal overflow`,
        ).toBeLessThanOrEqual(1);
        if (width === 1440 || width === 360) {
          const result = await new AxeBuilder({ page })
            .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
            .analyze();
          expect(
            result.violations.map((v) => ({
              id: v.id,
              nodes: v.nodes.map((n) => n.target),
            })),
            `${theme}/${width}${route}: accessibility`,
          ).toEqual([]);
        }
        if (
          [
            "/",
            "/app",
            "/app/verdicts/demo-study",
            "/app/activity",
            "/app/niches",
            "/profile",
          ].includes(route) &&
          (width === 360 || width === 1440)
        )
          await page.screenshot({
            path: `${artifacts}/${theme}-${width}-${route.replaceAll("/", "_") || "landing"}.png`,
            fullPage: true,
            animations: "disabled",
          });
      }
    }
  }
  expect(apiCalls).toEqual([]);
  expect(errors).toEqual([]);
});

test("mobile navigation, command palette, themes, demo interactions and approvals", async ({
  page,
}) => {
  const apiCalls: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname.startsWith("/api/"))
      apiCalls.push(request.method());
  });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/app?mode=demo");
  const opener = page.getByRole("button", { name: "Open navigation" });
  await expect(opener).toBeVisible();
  await opener.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await expect(opener).toBeFocused();
  await page.keyboard.press("Control+k");
  await page.getByRole("textbox", { name: "Search pages" }).fill("profile");
  await page
    .getByRole("button", { name: "Student profile", exact: true })
    .click();
  await expect(page).toHaveURL(/profile\?mode=demo/);
  await page
    .getByRole("combobox", { name: "Skills", exact: true })
    .fill("Machine learning");
  await expect(
    page.getByRole("option", { name: "Machine learning", exact: true }),
  ).toBeVisible();
  const pickerAudit = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(pickerAudit.violations.map((item) => item.id)).toEqual([]);
  await page.screenshot({
    path: `${artifacts}/profile-picker-mobile.png`,
    fullPage: true,
  });
  await page
    .getByRole("combobox", { name: "Skills", exact: true })
    .press("Enter");
  await expect(
    page.getByRole("button", {
      name: "Remove skill Machine learning",
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .fill("Custom student interest");
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .press("Enter");
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .press("Escape");
  await page.getByRole("button", { name: "Preview save", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("No profile was saved");
  await page.goto("/app/settings?mode=demo");
  await page.getByRole("radio", { name: "light", exact: true }).check();
  await page.getByLabel("Display density").selectOption("compact");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.locator("html")).toHaveAttribute("data-density", "compact");
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await page.getByRole("radio", { name: "system", exact: true }).check();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.goto("/app/verdicts/demo-study?mode=demo");
  await page
    .getByLabel("Preview another outcome")
    .selectOption("INSUFFICIENT EVIDENCE");
  await expect(
    page.getByRole("heading", { name: "There isn’t enough to conclude." }),
  ).toBeVisible();
  await page.getByRole("tab", { name: "evidence", exact: true }).click();
  await expect(page.getByRole("tabpanel")).toBeVisible();
  await page
    .getByRole("tab", { name: "evidence", exact: true })
    .press("ArrowRight");
  await expect(
    page.getByRole("tab", { name: "sensitivity", exact: true }),
  ).toBeFocused();
  await expect(
    page.getByRole("tab", { name: "sensitivity", exact: true }),
  ).toHaveAttribute("aria-selected", "true");
  await page.goto("/app/activity?mode=demo");
  await page.getByLabel("Preview run state").selectOption("failed");
  await expect(page.getByRole("status")).toContainText("DEMO failure");
  await page.getByRole("button", { name: "Preview retry recovery" }).click();
  await page.getByLabel("Preview run state").selectOption("running");
  await page.getByRole("button", { name: "Preview stop", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("DEMO stopped");
  await page.getByRole("button", { name: /approval/i }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("dialog")).toContainText(/synthetic|demo/i);
  await page
    .getByRole("button", { name: "Preview decline", exact: true })
    .click();
  await expect(page.getByText(/Demo decision: declined/)).toBeVisible();
  expect(apiCalls).toEqual([]);
});

test("network failure remains an error and never enables preview automatically", async ({
  page,
}) => {
  await page.route("**/api/auth/login", (route) => route.abort("failed"));
  await page.goto("/auth/login");
  await page.getByLabel("Email address").fill("ui-failure@example.test");
  await page
    .getByLabel("Password", { exact: true })
    .fill("temporary-test-password-123");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("gateway is unavailable");
  await expect(page).not.toHaveURL(/mode=demo/);
  await expect(page.getByText("Synthetic presentation data")).not.toBeVisible();
});

test("live gateway registration, profile, draft versions, niches and logout", async ({
  page,
}) => {
  test.skip(
    process.env.UI_LIVE_API !== "1",
    "Requires the existing local gateway, M2 and M7 stack.",
  );
  test.setTimeout(90000);
  const email = `ui-e2e-${crypto.randomUUID()}@example.com`;
  disposableEmail = email;
  const password = crypto.randomUUID().slice(0, 7) + "$";
  const forbiddenRequests: string[] = [];
  page.on("request", (request) => {
    if (/\/api\/(discover|validate|runs)/.test(request.url()))
      forbiddenRequests.push(request.method());
  });
  await page.goto("/auth/register");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(page).toHaveURL(/auth\/login/);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/onboarding/);
  for (const skill of [
    "Python",
    "React",
    "SQL",
    "Git",
    "Custom startup research",
  ]) {
    await page
      .getByRole("combobox", { name: "Skills", exact: true })
      .fill(skill);
    await page
      .getByRole("combobox", { name: "Skills", exact: true })
      .press("Enter");
  }
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .fill("Education");
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .press("Enter");
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .fill("Custom community learning");
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .press("Enter");
  await page
    .getByRole("combobox", { name: "Interests", exact: true })
    .press("Escape");
  await page.getByRole("button", { name: "Save & open workspace" }).click();
  await expect(page).toHaveURL(/\/app$/);
  await page
    .getByRole("link", { name: "Student profile", exact: true })
    .click();
  await page.getByLabel("Hours per week").fill("12");
  await expect(
    page.getByRole("button", {
      name: "Remove skill Custom startup research",
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Save profile", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Profile saved");
  await page.getByRole("link", { name: /Validate an idea/ }).click();
  await page.getByLabel("Idea title").fill("UI integration test draft");
  await page
    .getByLabel("Problem, first users and proposed scope")
    .fill("A disposable study-planning draft for browser integration testing.");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Draft saved" }),
  ).toBeVisible();
  await page
    .getByLabel("Problem, first users and proposed scope")
    .fill("Revised test scope for a smaller student planning draft.");
  await page
    .getByRole("button", { name: "Save new text version", exact: true })
    .click();
  await expect(
    page.getByRole("status").filter({ hasText: "version 2 saved" }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Ideas & history", exact: true })
    .click();
  await page.getByRole("button", { name: /UI integration test draft/ }).click();
  await page.getByText("Version 2", { exact: true }).click();
  await expect(
    page.getByText("Revised test scope for a smaller student planning draft.", {
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByLabel("Append a new text version")
    .fill("Third version appended through the history screen.");
  await page
    .getByRole("button", { name: "Save text version", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("version 3 saved");
  await page.getByRole("link", { name: "New idea", exact: true }).click();
  await page.getByLabel("Idea title").fill("UI comparison test draft");
  await page
    .getByLabel("Problem, first users and proposed scope")
    .fill("Second disposable idea for comparing stored draft text.");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Draft saved" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Compare ideas", exact: true }).click();
  await page
    .getByLabel("First saved idea")
    .selectOption({ label: "UI integration test draft" });
  await page
    .getByLabel("Second saved idea")
    .selectOption({ label: "UI comparison test draft" });
  await expect(
    page.getByText("Third version appended through the history screen.", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByText("Second disposable idea for comparing stored draft text.", {
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Niches & trends", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Load analysis", exact: true })
    .click();
  await expect(page.getByText(/real cards/)).toBeVisible({ timeout: 30000 });
  await page.getByText("How to interpret this map").click();
  await expect(page.getByText(/m7-rules-v1.1/)).toBeVisible();
  // Real local corpora can supply citations; an empty CI corpus must abstain.
  const inspectors = page.getByRole("button", {
    name: "Inspect evidence",
    exact: true,
  });
  for (const inspector of await inspectors.all()) {
    await inspector.click();
    const dialog = page.getByRole("dialog");
    for (const link of await dialog
      .getByRole("link", { name: "Open source" })
      .all()) {
      await expect(link).toHaveAttribute("href", /^https?:\/\//);
      await expect(link).toHaveAttribute("rel", "noopener noreferrer");
    }
    await expect(dialog).not.toContainText("DEMO_REFERENCE");
    await dialog.getByRole("button", { name: "Close dialog" }).click();
  }
  await expect(page.locator("main")).not.toContainText(
    "Synthetic presentation data",
  );
  await page
    .getByRole("link", { name: "Evidence library", exact: true })
    .click();
  await page.getByRole("textbox", { name: "Search evidence" }).fill("Python");
  await page
    .getByRole("button", { name: "Search corpus", exact: true })
    .click();
  await expect(page.getByText(/excerpts for/)).toBeVisible();
  await expect(page.locator("main")).not.toContainText(
    "gateway route deferred",
  );
  const stored = await page.evaluate(() => ({
    local: Object.keys(localStorage),
    session: Object.keys(sessionStorage),
  }));
  expect(stored.local.every((key) => key.startsWith("idea-studio."))).toBe(
    true,
  );
  expect(stored.session).toEqual([]);
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page).toHaveURL(/auth\/login/);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/app$/);
  await page
    .getByRole("link", { name: "Student profile", exact: true })
    .click();
  await expect(page.getByLabel("Hours per week")).toHaveValue("12");
  await expect(
    page.getByRole("button", {
      name: "Remove skill Custom startup research",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", {
      name: "Remove interest Education",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", {
      name: "Remove interest Custom community learning",
      exact: true,
    }),
  ).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/auth\/login/);
  expect(forbiddenRequests).toEqual([]);
});

test("live Qwen Validate, history, comparison, what-if and Discover", async ({
  page,
}) => {
  test.skip(
    process.env.UI_LIVE_QWEN !== "1",
    "Requires the real Step 5 stack and verified Ollama artifact.",
  );
  test.setTimeout(3_600_000);
  const casesFile = process.env.UI_EVIDENCE_CASES;
  expect(
    casesFile,
    "Set UI_EVIDENCE_CASES to a JSON file of relevant local-corpus cases.",
  ).toBeTruthy();
  const cases: {
    title: string;
    text: string;
    revisedText: string;
    niche: string;
  }[] = JSON.parse(await readFile(casesFile!, "utf8"));
  expect(cases.length).toBeGreaterThanOrEqual(2);

  const manifest = JSON.parse(
    await readFile("../../config/model-qwen-base.json", "utf8"),
  );
  const report: Record<string, unknown> = {
    startedAt: new Date().toISOString(),
    cases: [],
  };
  const results: object[] = [];
  report.cases = results;
  const output = "../../output/step5/qwen3b-browser";
  await mkdir(output, { recursive: true });
  const email = `ui-e2e-${crypto.randomUUID()}@example.com`;
  disposableEmail = email;
  const password = `Ui-q8!${crypto.randomUUID()}`;
  const main = page.locator("main");
  const navigate = async (name: RegExp) =>
    page.getByRole("link", { name }).first().click();
  const waitForRun = async (
    kind: string,
    submit: () => Promise<void>,
  ): Promise<ProductRun> => {
    const started = Date.now();
    const terminal = page.waitForResponse(
      async (response) => {
        if (
          response.request().method() !== "GET" ||
          !response.ok() ||
          !/\/api\/runs\/[a-f0-9-]+$/.test(new URL(response.url()).pathname)
        )
          return false;
        const body = runSchema.safeParse(await response.json());
        return (
          body.success &&
          body.data.kind === kind &&
          ["completed", "failed", "cancelled"].includes(body.data.status)
        );
      },
      { timeout: 650000 },
    );
    await submit();
    const run = runSchema.parse(await (await terminal).json());
    results.push({
      kind,
      status: run.status,
      runId: run.run_id,
      seconds: (Date.now() - started) / 1000,
      error: run.error,
      stages: run.events.map((event) => event.stage),
      evaluations: run.results.map((evaluation) => ({
        id: evaluation.idea_id,
        version: evaluation.version,
        verdict: evaluation.decision.verdict,
        scores: evaluation.decision.scores.map((score) => ({
          dimension: score.dimension,
          score: score.score,
          model: score.model,
          evidenceIds: score.evidence_ids,
          reason: score.reason,
        })),
        evidence: evaluation.snapshot.evidence.items,
      })),
    });
    expect(
      run.status,
      `Real ${kind} run ${run.run_id} ended with ${run.error}`,
    ).toBe("completed");
    await expect(
      page.getByRole("heading", { name: /completed/i }),
    ).toBeVisible();
    for (const evaluation of run.results) {
      const allowed = new Set(
        evaluation.snapshot.evidence.items
          .filter((item) => !item.synthetic)
          .map((item) => item.evidence_id),
      );
      expect(evaluation.decision.scores).toHaveLength(6);
      for (const score of evaluation.decision.scores) {
        expect(score.mock).toBe(false);
        if (score.score !== null) {
          expect(score.model).toContain(manifest.ollama.digest);
          expect(score.evidence_ids.length).toBeGreaterThan(0);
          expect(score.evidence_ids.every((id) => allowed.has(id))).toBe(true);
        }
      }
    }
    return run;
  };
  async function fillValidation(title: string, input: string) {
    await navigate(/Validate an idea/);
    await page.getByLabel("Idea title").fill(title);
    await page
      .getByLabel("Problem, first users and proposed scope")
      .fill(input);
  }
  try {
    await page.goto("/auth/register");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page
      .getByRole("button", { name: "Create account", exact: true })
      .click();
    await expect(page).toHaveURL(/auth\/login/);
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page).toHaveURL(/onboarding/);
    const skills = page.getByRole("combobox", { name: "Skills" });
    for (const skill of ["Python", "React", "SQL", "Git", "Research"]) {
      await skills.fill(skill);
      await skills.press("Enter");
    }
    const interests = page.getByRole("combobox", { name: "Interests" });
    await interests.fill("Education");
    await interests.press("Enter");
    await page.getByRole("button", { name: "Save & open workspace" }).click();
    await expect(page).toHaveURL(/\/app$/);

    const approval = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/workflows/ready" &&
        response.ok(),
    );
    await navigate(/Validate an idea/);
    const ready = readySchema.parse(await (await approval).json());
    expect(ready.model.provider).toBe("ollama");
    expect(ready.model.revision).toBe(`ollama:${manifest.ollama.digest}`);
    report.model = ready.model;

    const evaluated = [];
    for (const fixture of cases) {
      await fillValidation(fixture.title, fixture.text);
      const run = await waitForRun("validate", () =>
        page.getByRole("button", { name: "Request verdict" }).click(),
      );
      const evaluation = run.results[0];
      expect(evaluation).toBeDefined();
      const evidence = evaluation.snapshot.evidence.items.filter(
        (item) => !item.synthetic,
      );
      expect(
        new Set(evidence.map((item) => item.card_id)).size,
      ).toBeGreaterThanOrEqual(3);
      expect(
        new Set(evidence.map((item) => item.source)).size,
      ).toBeGreaterThanOrEqual(2);
      expect(
        evaluation.decision.scores.some((score) => score.score !== null),
      ).toBe(true);
      const links = main.locator("blockquote").getByRole("link");
      expect(await links.count()).toBeGreaterThan(0);
      await expect(links.first()).toHaveAttribute("href", /^https?:\/\//);
      evaluated.push(evaluation);
      await page.screenshot({
        path: `${output}/validate-${evaluated.length}.png`,
      });
    }
    await page
      .getByLabel("Apply a concrete scope change")
      .fill(cases.at(-1)!.revisedText);
    const revised = await waitForRun("whatif", () =>
      page
        .getByRole("button", { name: "Re-evaluate as a new version" })
        .click(),
    );
    expect(revised.results[0].idea_id).toBe(evaluated.at(-1)!.idea_id);
    expect(revised.results[0].version).toBe(evaluated.at(-1)!.version + 1);
    await navigate(/Ideas & history/);
    await expect(
      main.getByText(new RegExp(`v${evaluated.at(-1)!.version} ·`)).first(),
    ).toBeVisible();
    await navigate(/Compare ideas/);
    await page
      .getByLabel("First saved idea")
      .selectOption(evaluated[0].idea_id);
    await page
      .getByLabel("Second saved idea")
      .selectOption(evaluated[1].idea_id);
    await page.getByRole("button", { name: "Compare evaluations" }).click();
    await expect(
      main.getByText(/same verdict configuration|Configurations differ/),
    ).toBeVisible();
    await fillValidation("Unscoped idea", "A small tool.");
    await page.getByRole("button", { name: "Request verdict" }).click();
    await expect(
      page.getByRole("button", { name: "Continue with clarification" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Cancel run" }).click();
    await expect(
      page.getByRole("heading", { name: /cancelled/i }),
    ).toBeVisible();
    await fillValidation("Unusual campus equipment", "A small tool.");
    await page.getByRole("button", { name: "Request verdict" }).click();
    await expect(
      page.getByRole("button", { name: "Continue with clarification" }),
    ).toBeVisible();
    await main
      .locator("textarea")
      .fill(
        "University botany researchers need to annotate an offline inventory of " +
          "eighteenth century greenhouse thermometers without integrating any external services.",
      );
    const poor = await waitForRun("validate", () =>
      page.getByRole("button", { name: "Continue with clarification" }).click(),
    );
    expect(
      poor.events.some((event) => event.stage === "awaiting_clarification"),
    ).toBe(true);
    expect(poor.results[0].decision.verdict).toBe("INSUFFICIENT_EVIDENCE");
    await expect(
      main.getByText("INSUFFICIENT EVIDENCE", { exact: true }),
    ).toBeVisible();
    for (const niche of [cases[0].niche, ""]) {
      await navigate(/Discover ideas/);
      await page.getByLabel("Explore a niche").fill(niche);
      await waitForRun("discover", () =>
        page.getByRole("button", { name: "Discover ideas" }).click(),
      );
    }
    report.status = "PASS";
  } finally {
    await writeFile(
      `${output}/results.json`,
      JSON.stringify({ status: "FAIL", ...report }, null, 2),
    );
  }
});
