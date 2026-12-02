import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";
import { existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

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
for line in Path('.env').read_text().splitlines() if Path('.env').exists() else []:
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
