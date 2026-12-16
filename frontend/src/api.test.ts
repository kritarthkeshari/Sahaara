import { afterEach, expect, test, vi } from "vitest";
import { api, ApiError, formatDetail, setDevPhone } from "./api";
import { fakeFetch } from "./test/fakeFetch";

afterEach(() => {
  vi.unstubAllGlobals();
  setDevPhone(null);
});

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
