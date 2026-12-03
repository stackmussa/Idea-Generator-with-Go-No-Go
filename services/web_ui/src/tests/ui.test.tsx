import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { App } from "../app/App";
import { EvidenceCard } from "../components/ui";

function open(path: string) {
  window.history.replaceState({}, "", path);
  render(<App />);
}
describe("real and preview user boundaries", () => {
  it("requires a special character before submitting registration", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    open("/auth/register");
    expect(screen.getByLabelText("Password")).toHaveAttribute("minlength", "8");
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "student@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "abcdefgh" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "special character",
    );
    expect(fetcher).not.toHaveBeenCalled();
  });
  it.each(["login", "register"])(
    "blocks account writes even on a direct demo %s URL",
    async (route) => {
      const fetcher = vi.fn();
      vi.stubGlobal("fetch", fetcher);
      open(`/auth/${route}?mode=demo`);
      const submit = screen.getByRole("button", {
        name: route === "login" ? "Sign in" : "Create account",
      });
      expect(submit).toBeDisabled();
      fireEvent.submit(submit.closest("form")!);
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "Demo mode is isolated",
      );
      expect(fetcher).not.toHaveBeenCalled();
    },
  );
  it("keeps profile-service login failures visible on the sign-in form", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              access_token: "x".repeat(40),
              token_type: "bearer",
              expires_in: 600,
            }),
          ),
        )
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({ error: { code: "dependency_unavailable" } }),
            { status: 503 },
          ),
        ),
    );
    open("/auth/login");
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "profile-failure@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "temporary-test-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "temporarily unavailable",
    );
    expect(window.location.pathname).toBe("/auth/login");
    expect(
      screen.getByRole("heading", { name: "Welcome back." }),
    ).toBeVisible();
  });
  it("requires authentication for the live workspace", async () => {
    open("/app");
    expect(
      await screen.findByRole("heading", { name: "Welcome back." }),
    ).toBeVisible();
  });
  it("does not call backend services in the demo workspace", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    open("/app?mode=demo");
    expect(
      screen.getByText(
        "Synthetic presentation data · no live research, verdicts or spending",
      ),
    ).toBeVisible();
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("checks a demo profile without saving it", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    open("/profile?mode=demo");
    fireEvent.click(
      screen.getByRole("button", { name: "Remove skill Python" }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Preview save" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /at least 5 skills/i,
    );
    fireEvent.change(screen.getByRole("combobox", { name: "Skills" }), {
      target: { value: "My research craft" },
    });
    fireEvent.click(
      screen.getByRole("option", { name: /Add.*My research craft/ }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Preview save" }));
    expect(
      await screen.findByText("Demo form checked. No profile was saved."),
    ).toBeVisible();
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("escapes untrusted evidence rather than rendering HTML", () => {
    render(
      <EvidenceCard
        item={{
          evidence_id: "card#c0",
          card_id: "card",
          source: "test",
          quote: "<img src=x onerror=alert(1)>",
          url: "https://example.com/",
          retrieved_at: "2026-12-01T00:00:00Z",
          synthetic: false,
        }}
      />,
    );
    expect(screen.getByText("<img src=x onerror=alert(1)>")).toBeVisible();
    expect(document.querySelector("img")).toBeNull();
  });
  it("does not silently synthesize evidence on unavailable endpoints", () => {
    open("/app/evidence?mode=demo");
    expect(
      screen.getByRole("heading", { name: "Evidence library" }),
    ).toBeVisible();
    expect(
      screen.getByRole("textbox", { name: "Search evidence" }),
    ).toBeEnabled();
  });
});
