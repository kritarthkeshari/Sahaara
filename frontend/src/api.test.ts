import { afterEach, expect, test, vi } from "vitest";
import {
  api, ApiError, apiImageUrl, errorForParent, formatDetail, setDevPhone, TOO_SLOW, UNREACHABLE,
} from "./api";
import { fakeFetch, keyOf, NO_NETWORK } from "./test/fakeFetch";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  setDevPhone(null);
});

const failure = (request: Promise<unknown>): Promise<ApiError> =>
  request.then(() => { throw new Error("it worked"); }, (e) => e);

test("sends the dev login header when signed in", async () => {
  const calls = fakeFetch({ "GET /families": { body: [] } });
  setDevPhone("+919800000001");

  await api("/families");

  expect((calls[0].init.headers as Record<string, string>)["X-Dev-User"]).toBe("+919800000001");
});

test("sends JSON bodies as POST with a content type", async () => {
  const calls = fakeFetch({ "POST /families": { status: 201, body: { id: "f1" } } });

  await api("/families", { json: { name: "x" } });

  expect(calls[0].init.body).toBe('{"name":"x"}');
  expect((calls[0].init.headers as Record<string, string>)["Content-Type"]).toBe(
    "application/json",
  );
});

test("an answer without a body is fine", async () => {
  fakeFetch({ "DELETE /history/h1": { status: 204 } });
  expect(await api("/history/h1", { method: "DELETE" })).toBeUndefined();
});

// --- What went wrong ---

test("turns error responses into an ApiError with a readable message", async () => {
  fakeFetch({
    "POST /x": { status: 422, body: { detail: [{ msg: "Value error, Amlodipine: choose at least one time of day" }] } },
  });

  await expect(api("/x", { json: {} })).rejects.toEqual(
    new ApiError(422, "Amlodipine: choose at least one time of day"),
  );
});

test("formatDetail handles plain strings and lists", () => {
  expect(formatDetail("Not logged in")).toBe("Not logged in");
  expect(formatDetail([{ msg: "a" }, { msg: "b" }])).toBe("a · b");
});

test("an error on our side shows its reference, to find it in the logs", async () => {
  fakeFetch({
    "GET /broken": { status: 500, body: { detail: "Something went wrong on our side." }, headers: { "X-Request-ID": "ab12" } },
    "GET /refused": { status: 404, body: { detail: "Not found" }, headers: { "X-Request-ID": "cd34" } },
  });

  expect((await failure(api("/broken"))).detail).toBe("Something went wrong on our side. (reference ab12)");
  expect((await failure(api("/refused"))).detail).toBe("Not found"); // nothing to look up
});

test("an error page that isn't from our API still gives a message", async () => {
  const page = (statusText: string) => vi.stubGlobal("fetch", async () => new Response("<h1>Bad gateway</h1>", { status: 502, statusText }));

  page("Bad Gateway");
  expect(await failure(api("/x"))).toMatchObject({ status: 502, detail: "Bad Gateway" });
  page(""); // over HTTP/2 there's no status text
  expect((await failure(api("/x"))).detail).toBe("Something went wrong");
});

test("without a connection it says so", async () => {
  fakeFetch({ "GET /x": NO_NETWORK });

  const error = await failure(api("/x"));

  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({ status: 0, detail: UNREACHABLE, refused: false });
  expect((error.cause as Error).message).toBe("Failed to fetch"); // for the developer
});

test("only a clear no from the API counts as refused", () => {
  expect([0, 400, 403, 409, 422, 429, 500, 502].filter((status) => new ApiError(status, "").refused))
    .toEqual([400, 403, 409, 422, 429]);
});

test("the parent reads what went wrong in Hindi first", () => {
  expect(errorForParent(new ApiError(0, UNREACHABLE))).toMatch(/^CareBridge से .* · Can't reach CareBridge/);
  expect(errorForParent(new ApiError(500, "Server error"))).toBe("कुछ गड़बड़ हुई · Something went wrong");
  expect(errorForParent(new TypeError("x is undefined"))).toBe("कुछ गड़बड़ हुई · Something went wrong");
  expect(errorForParent(new ApiError(403, "Not your record"))).toBe("Not your record");
});

// --- How long to wait ---

// A server that takes the request and never answers.
function silentServer() {
  vi.useFakeTimers();
  vi.stubGlobal("fetch", (_url: string, { signal }: RequestInit) =>
    new Promise((_, reject) => signal!.addEventListener("abort", () => reject(signal!.reason))));
}

const photo = () => {
  const form = new FormData();
  form.append("file", new File(["photo"], "rx.jpg", { lastModified: 1 }));
  return form;
};

test.each([
  ["a page", 20, () => api("/x")],
  ["an upload", 120, () => api("/x", { form: photo() })],
  ["a photo", 60, () => apiImageUrl("/x")],
  ["its own limit", 5, () => api("/x", { seconds: 5 })],
])("gives up when no answer comes: %s after %i seconds", async (_what, seconds, ask) => {
  silentServer();
  let error: ApiError | null = null;
  const asked = failure(ask()).then((e) => { error = e; });

  await vi.advanceTimersByTimeAsync(seconds * 1000 - 1);
  expect(error).toBeNull(); // still waiting
  await vi.advanceTimersByTimeAsync(1);
  await asked;

  expect(error).toMatchObject({ status: 0, detail: TOO_SLOW });
});

test("the time limit covers the whole answer, not only its beginning", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("fetch", async (_url: string, { signal }: RequestInit) => ({
    ok: true, status: 200,
    json: () => new Promise((_, reject) => signal!.addEventListener("abort", () => reject(signal!.reason))),
  }));

  const asked = failure(api("/x"));
  await vi.advanceTimersByTimeAsync(20_000);

  expect((await asked).detail).toBe(TOO_SLOW);
});

test("nothing is left running after an answer", async () => {
  vi.useFakeTimers();
  fakeFetch({ "GET /x": { body: 1 } });
  await api("/x");
  expect(vi.getTimerCount()).toBe(0);
});

// --- The key that keeps an action from being done twice ---

const refill = (units = 10) => api("/medicines/m1/refills", { json: { units } });

test("an action has a key; looking something up or setting a value needs none", async () => {
  const calls = fakeFetch({ "POST /x": { body: 1 }, "GET /x": { body: 1 }, "PUT /x": { body: 1 } });

  await api("/x", { method: "POST" });
  await api("/x");
  await api("/x", { method: "PUT", json: {} });

  expect(keyOf(calls[0])).toMatch(/^[0-9a-f]{32}$/);
  expect([keyOf(calls[1]), keyOf(calls[2])]).toEqual([undefined, undefined]);
});

test.each([
  ["no answer", NO_NETWORK],
  ["an error on our side", () => ({ status: 503, body: { detail: "Try again" } })],
])("sent again after %s, it has the same key", async (_why, reply) => {
  const calls = fakeFetch({ "POST /medicines/m1/refills": reply });

  await failure(refill());
  await failure(refill());

  expect(keyOf(calls[1])).toBe(keyOf(calls[0]));
});

test("two quick presses are the same action", async () => {
  const calls = fakeFetch({ "POST /medicines/m1/refills": { status: 201, body: {} } });

  await Promise.all([refill(), refill()]);

  expect(keyOf(calls[1])).toBe(keyOf(calls[0]));
});

test("after an answer, the next one like it is a new action", async () => {
  let status = 201;
  const calls = fakeFetch({ "POST /medicines/m1/refills": () => ({ status, body: { detail: "No" } }) });

  await refill();
  await refill(); // another strip of 10, meant
  status = 422;
  await failure(refill());
  await failure(refill()); // refused, so nothing was done

  expect(new Set(calls.map(keyOf)).size).toBe(4);
});

test("something else sent meanwhile has a key of its own", async () => {
  const calls = fakeFetch({ "POST /medicines/m1/refills": NO_NETWORK });

  await failure(refill(10));
  await failure(refill(20));

  expect(keyOf(calls[1])).not.toBe(keyOf(calls[0]));
});

test("after ten minutes it is meant as a new action", async () => {
  vi.useFakeTimers();
  const calls = fakeFetch({ "POST /medicines/m1/refills": NO_NETWORK });

  await failure(refill());
  vi.setSystemTime(Date.now() + 9 * 60_000);
  await failure(refill());
  vi.setSystemTime(Date.now() + 2 * 60_000);
  await failure(refill());

  const [first, second, third] = calls.map(keyOf);
  expect(second).toBe(first);
  expect(third).not.toBe(first);
});

test("the same photo chosen again is recognised, another one isn't", async () => {
  const calls = fakeFetch({ "POST /x": NO_NETWORK });
  const other = new FormData();
  other.append("file", new File(["another"], "rx2.jpg", { lastModified: 2 }));

  await failure(api("/x", { form: photo() }));
  await failure(api("/x", { form: photo() }));
  await failure(api("/x", { form: other }));

  const [first, again, another] = calls.map(keyOf);
  expect(again).toBe(first);
  expect(another).not.toBe(first);
});
