import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import OpsPage from "./OpsPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const METRICS = {
  llm_calls: 3,
  llm_by_purpose: { intent_classify: 3 },
  llm_by_status: { ok: 2, timeout: 1 },
  latency_ms_avg: 2000,
  latency_ms_p50: 2000,
  latency_ms_p95: 2900,
  input_tokens: 2400,
  output_tokens: 60,
  cost_usd: 0.0002,
  messages_by_status: { sent: 7, failed: 1 },
  inbound_messages: 4,
  llm_errors: 1,
  failed_sends: 1,
};

test("shows LLM latency, tokens, cost and error counts", async () => {
  fakeFetch({ "GET /ops/metrics": { body: METRICS } });

  render(<OpsPage />);

  expect(await screen.findAllByText("2000 ms")).toHaveLength(2); // average and p50
  expect(screen.getByText("2900 ms")).toBeTruthy();
  expect(screen.getByText("$0.000200")).toBeTruthy();
  expect(screen.getByText("failed AI calls").previousSibling?.textContent).toBe("1");
  expect(screen.getByText("failed Telegram sends").previousSibling?.textContent).toBe("1");
  expect(screen.getByText("timeout")).toBeTruthy();
});

test("no calls yet shows dashes, not zeros", async () => {
  fakeFetch({ "GET /ops/metrics": { body: { ...METRICS, llm_calls: 0, latency_ms_avg: null,
    latency_ms_p50: null, latency_ms_p95: null, llm_by_status: {}, llm_by_purpose: {} } } });

  render(<OpsPage />);

  expect((await screen.findAllByText("–")).length).toBe(3);
});

test("non-owners see the server's reason", async () => {
  fakeFetch({ "GET /ops/metrics": { status: 403, body: { detail: "Only a family owner can see this" } } });

  render(<OpsPage />);

  expect(await screen.findByText("Only a family owner can see this")).toBeTruthy();
});
