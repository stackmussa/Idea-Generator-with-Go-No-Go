import { describe, expect, it, vi } from "vitest";
import { z } from "zod";
import { request, errorMessage, ApiError } from "../services/api";

describe("gateway isolation and safe errors", () => {
  it("blocks demo actions before any network access", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    await expect(
      request("/ideas", z.array(z.string()), {
        demo: true,
        method: "POST",
        data: { title: "synthetic" },
      }),
    ).rejects.toMatchObject({ code: "demo_only" });
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("keeps bearer credentials in headers, omits cookies and rejects redirects", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response('{"ok":true}'));
    vi.stubGlobal("fetch", fetcher);
    await request("/profile", z.object({ ok: z.boolean() }), {
      token: "memory-only",
    });
    expect(fetcher).toHaveBeenCalledWith(
      "/api/profile",
      expect.objectContaining({
        credentials: "omit",
        redirect: "error",
        headers: expect.objectContaining({
          Authorization: "Bearer memory-only",
        }),
      }),
    );
    expect(localStorage.length + sessionStorage.length).toBe(0);
  });
  it("rejects cross-origin runtime configuration without transmitting a credential", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    window.__IDEA_CONFIG__ = { apiBase: "https://example.org/api" };
    await expect(
      request("/profile", z.object({}), { token: "private" }),
    ).rejects.toMatchObject({ code: "invalid_response" });
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("expires authenticated sessions on 401 and never displays raw service messages", async () => {
    const listener = vi.fn();
    window.addEventListener("idea-session-expired", listener);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: "authentication_required",
              message: "private traceback secret",
            },
          }),
          { status: 401 },
        ),
      ),
    );
    const failure = await request("/profile", z.object({}), {
      token: "private",
    }).catch((e) => e);
    expect(listener).toHaveBeenCalledOnce();
    expect(errorMessage(failure)).not.toContain("secret");
    window.removeEventListener("idea-session-expired", listener);
  });
  it("rejects incompatible success payloads instead of inserting mock values", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response('{"wrong":3}')),
    );
    await expect(
      request("/profile", z.object({ name: z.string() })),
    ).rejects.toMatchObject({ code: "invalid_response" });
  });
  it("reports connection failures without switching to demo", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("private detail")),
    );
    await expect(request("/profile", z.object({}))).rejects.toMatchObject({
      code: "network",
    });
    expect(errorMessage(new Error("private"))).not.toContain("private");
    expect(errorMessage(new ApiError("forbidden", 403))).toContain(
      "cannot access",
    );
  });
  it("supports canonical no-content logout", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 204 })),
    );
    await expect(
      request("/auth/logout", null, { method: "POST" }),
    ).resolves.toBeUndefined();
  });
});
