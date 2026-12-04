import type { z } from "zod";

declare global {
  interface Window {
    __IDEA_CONFIG__?: { apiBase?: string };
  }
}
export class ApiError extends Error {
  constructor(
    public code: string,
    public status = 0,
    public requestId?: string,
  ) {
    super(
      messages[code] ||
        "The service could not complete this request. Please try again.",
    );
  }
}
const messages: Record<string, string> = {
  network: "The gateway is unavailable. Check your connection and try again.",
  timeout: "The request took too long. Please try again.",
  invalid_response:
    "The service returned an unsupported response. Please try again later.",
  invalid_credentials: "The email or password is incorrect.",
  authentication_required: "Your session has ended. Please sign in again.",
  conflict:
    "This conflicts with an existing record or newer version. Refresh and try again.",
  validation_error: "Please check the form and try again.",
  not_found: "This record could not be found.",
  forbidden: "Your account cannot access this record.",
  rate_limited: "Too many requests. Wait a minute before trying again.",
  dependency_unavailable:
    "This service is temporarily unavailable. Please try again.",
  demo_only:
    "Demo mode is isolated from live accounts. Leave demo mode to use this action.",
};
export interface RequestOptions {
  method?: string;
  data?: unknown;
  token?: string;
  demo?: boolean;
  timeout?: number;
  idempotencyKey?: string;
}
export async function request<T>(
  path: string,
  schema: z.ZodType<T> | null,
  options: RequestOptions = {},
): Promise<T> {
  if (options.demo) throw new ApiError("demo_only");
  const prefix = window.__IDEA_CONFIG__?.apiBase || "/api";
  const base = new URL(prefix, window.location.origin);
  if (base.origin !== window.location.origin || base.search || base.hash)
    throw new ApiError("invalid_response");
  const controller = new AbortController();
  const timer = window.setTimeout(
    () => controller.abort(),
    options.timeout || 15000,
  );
  try {
    let response: Response;
    try {
      response = await fetch(base.pathname.replace(/\/$/, "") + path, {
        method: options.method || "GET",
        credentials: "omit",
        redirect: "error",
        signal: controller.signal,
        headers: {
          Accept: "application/json",
          ...(options.idempotencyKey
            ? { "Idempotency-Key": options.idempotencyKey }
            : {}),
          ...(options.data !== undefined
            ? { "Content-Type": "application/json" }
            : {}),
          ...(options.token
            ? { Authorization: `Bearer ${options.token}` }
            : {}),
        },
        body:
          options.data !== undefined ? JSON.stringify(options.data) : undefined,
      });
    } catch {
      throw new ApiError(controller.signal.aborted ? "timeout" : "network");
    }
    if (!response.ok) {
      let code = "dependency_unavailable";
      let requestId: string | undefined;
      try {
        const body = await response.json();
        code = typeof body?.error?.code === "string" ? body.error.code : code;
        requestId =
          typeof body?.request_id === "string" ? body.request_id : undefined;
      } catch {
        /* safe fallback */
      }
      if (response.status === 401 && options.token)
        window.dispatchEvent(new Event("idea-session-expired"));
      throw new ApiError(code, response.status, requestId);
    }
    if (response.status === 204 && !schema) return undefined as T;
    try {
      return schema!.parse(await response.json());
    } catch {
      throw new ApiError("invalid_response", response.status);
    }
  } finally {
    window.clearTimeout(timer);
  }
}
export const errorMessage = (error: unknown) =>
  error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
