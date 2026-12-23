import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { MessageLogItem } from "../types";
import MessageLog, { replyText } from "./MessageLog";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const base = { text: null, status: null, error: null, intent: null, intent_source: null };
const ITEMS: MessageLogItem[] = [  // newest first, as the API returns them
  { ...base, direction: "in", at: "2026-12-17T02:35:00Z", kind: "button", intent: "taken",
    intent_source: "button" },
  { ...base, direction: "out", at: "2026-12-17T02:30:00Z", kind: "reminder",
    text: "दवाई का समय हो गया है।", status: "sent" },
];

test("shows the conversation oldest first, bot and parent", async () => {
  fakeFetch({ "GET /parents/p1/messages?limit=30": { body: ITEMS } });

  render(<MessageLog parentId="p1" />);

  const bubbles = await screen.findAllByRole("listitem");
  expect(bubbles[0].textContent).toMatch(/दवाई का समय/);
  expect(bubbles[0].textContent).toMatch(/Bot · 17 Dec, 08:00 · sent/);
  expect(bubbles[1].textContent).toMatch(/Taken \(tapped a button\)/);
});

test("says how far each message got, and why one failed", async () => {
  fakeFetch({ "GET /parents/p1/messages?limit=30": { body: [ // newest first
    { ...ITEMS[1], status: "waiting" },
    { ...ITEMS[1], status: "opened" },
    { ...ITEMS[1], status: "failed", error: "parent has not given consent" }] } });

  render(<MessageLog parentId="p1" />);

  const bubbles = await screen.findAllByRole("listitem");
  expect(bubbles[0].textContent).toMatch(/not delivered: parent has not given consent$/);
  expect(bubbles[1].textContent).toMatch(/· opened$/);
  expect(bubbles[2].textContent).toMatch(/· not opened yet$/);
});

test("reply labels say how the reply was understood", () => {
  expect(replyText({ ...ITEMS[0], intent: "help", intent_source: "safety_net" }))
    .toBe("Asked for help (SOS) (emergency word, no AI)");
  expect(replyText({ ...ITEMS[0], intent: "unknown", intent_source: "llm_low_confidence" }))
    .toBe("Unclear: sent to family (AI unsure)");
  expect(replyText({ ...ITEMS[0], kind: "command" })).toBe("Connected their chat");
});

test("opens at the newest message", async () => {
  // jsdom has no layout, so give the list a height to scroll to.
  vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(900);
  fakeFetch({ "GET /parents/p1/messages?limit=30": { body: ITEMS } });

  render(<MessageLog parentId="p1" />);

  expect((await screen.findByRole("list")).scrollTop).toBe(900);
  vi.restoreAllMocks();
});

test("empty history says so", async () => {
  fakeFetch({ "GET /parents/p1/messages?limit=30": { body: [] } });

  render(<MessageLog parentId="p1" />);

  expect(await screen.findByText("No messages yet.")).toBeTruthy();
});
