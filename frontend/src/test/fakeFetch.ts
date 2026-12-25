import { vi } from "vitest";

// A fake fetch for component tests: answers by "METHOD /path" and records
// every request so tests can check what was sent.

type Reply = { status?: number; body?: unknown; headers?: Record<string, string> };
export type Recorded = { method: string; path: string; init: RequestInit };

export function fakeFetch(routes: Record<string, Reply | (() => Reply)>) {
  const calls: Recorded[] = [];
  const fn = vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET";
    const path = url.replace(/^\/api\/v1/, "");
    calls.push({ method, path, init });
    const route = routes[`${method} ${path}`];
    if (!route) throw new Error(`no fake route for ${method} ${path}`);
    const reply = typeof route === "function" ? route() : route;
    const status = reply.status ?? 200;
    return {
      ok: status < 400,
      status,
      statusText: "fake",
      headers: new Headers(reply.headers),
      json: async () => reply.body,
      blob: async () => new Blob(["img"]),
    };
  });
  vi.stubGlobal("fetch", fn);
  return calls;
}

// The connection is gone: what a browser does without a network.
export const NO_NETWORK = () => { throw new TypeError("Failed to fetch"); };

// The key an action was sent with (api.ts).
export const keyOf = (call: Recorded) =>
  (call.init.headers as Record<string, string>)["Idempotency-Key"];
