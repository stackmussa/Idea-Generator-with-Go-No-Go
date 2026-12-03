import { describe, expect, it } from "vitest";
import {
  profileInput,
  evidenceSchema,
  sessionSchema,
} from "../services/contracts";
import { demoProfile, demoDimensions } from "../fixtures/preview";
import { workspaceHref } from "../components/ui";

describe("canonical browser contracts", () => {
  const {
    skills,
    interests,
    hours_per_week,
    weeks_available,
    team_size,
    compute,
    goal,
  } = demoProfile;
  const input = {
    skills,
    interests,
    hours_per_week,
    weeks_available,
    team_size,
    compute,
    goal,
  };
  it("accepts official profile enums and trims labels", () => {
    expect(
      profileInput.parse({
        ...input,
        skills: [" Python ", "React", "SQL", "Git", "Research"],
      }).skills[0],
    ).toEqual("Python");
  });
  it.each([
    { hours_per_week: 169 },
    { weeks_available: 0 },
    { team_size: 1.5 },
    { compute: "cluster" },
    { skills: ["Python", "python"] },
    { skills: [] },
    { skills: Array.from({ length: 21 }, (_, i) => `Skill ${i}`) },
    { interests: Array(31).fill("x") },
    { unexpected: true },
  ])("rejects invalid profile %j", (invalid) => {
    expect(profileInput.safeParse({ ...input, ...invalid }).success).toBe(
      false,
    );
  });
  const evidence = {
    evidence_id: "card1#c0",
    card_id: "card1",
    quote: "<script>untrusted</script>",
    source: "github",
    url: "https://github.com/example",
    retrieved_at: "2026-12-01T00:00:00Z",
    synthetic: false,
  };
  it("accepts canonical citations, rejects mismatched cards and unsafe links", () => {
    expect(evidenceSchema.parse(evidence).quote).toContain("<script>");
    expect(
      evidenceSchema.safeParse({ ...evidence, card_id: "other" }).success,
    ).toBe(false);
    expect(
      evidenceSchema.safeParse({ ...evidence, url: "javascript:alert(1)" })
        .success,
    ).toBe(false);
  });
  it("requires the actual opaque bearer session contract", () => {
    expect(
      sessionSchema.safeParse({
        access_token: "t".repeat(40),
        token_type: "bearer",
        expires_in: 600,
      }).success,
    ).toBe(true);
    expect(
      sessionSchema.safeParse({
        access_token: "short",
        token_type: "JWT",
        expires_in: 600,
      }).success,
    ).toBe(false);
  });
  it("retains demo flags alongside existing query parameters and profile navigation", () => {
    expect(workspaceHref("/app/history?idea=test", true)).toBe(
      "/app/history?idea=test&mode=demo",
    );
    expect(workspaceHref("/profile", true)).toBe("/profile?mode=demo");
    expect(workspaceHref("/auth/login", true)).toBe("/auth/login");
  });
  it("keeps fixed what-if examples internally consistent without a production scorer", () => {
    expect(demoDimensions.reduce((sum, d) => sum + d.weight, 0)).toBe(100);
    expect(
      demoDimensions.reduce((sum, d) => sum + (d.value * d.weight) / 5, 0),
    ).toBe(67.5);
    expect(
      demoDimensions.reduce((sum, d) => sum + (d.next * d.weight) / 5, 0),
    ).toBe(72);
  });
});
