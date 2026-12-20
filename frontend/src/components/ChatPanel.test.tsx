import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch, type Recorded } from "../test/fakeFetch";
import type { Alert } from "../types";
import { ALERTS_CHANGED } from "./AlertsPanel";
import ChatPanel, { MAX_HISTORY, MAX_QUESTION } from "./ChatPanel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const reply = (text: string, kind = "answer") =>
  ({ body: { reply: text, kind, guardrail: null, sos_raised: false } });

// The bodies of every POST /chat, in order.
const asked = (calls: Recorded[]) =>
  calls.filter((c) => c.path === "/chat").map((c) => JSON.parse(String(c.init.body)));

const NO_SOS = { "GET /families/f1/alerts?kind=sos": { body: [] } };

function type(text: string) {
  fireEvent.change(screen.getByRole("textbox"), { target: { value: text } });
}

test("a question goes to the API with the role and family, and the reply is shown", async () => {
  const calls = fakeFetch({ "POST /chat": reply("Metformin 500 mg, at 9 pm.") });
  render(<ChatPanel role="parent" familyId="f1" />);

  type("  Raat ko kaunsi dawai hai?  ");
  fireEvent.click(screen.getByRole("button", { name: "पूछें · Ask" }));

  expect(await screen.findByText("Metformin 500 mg, at 9 pm.")).toBeTruthy();
  expect(asked(calls)).toEqual([{ role: "parent", family_id: "f1",
    messages: [{ role: "user", text: "Raat ko kaunsi dawai hai?" }] }]);
  expect(calls.map((c) => c.path)).toEqual(["/chat"]); // a parent's chat loads no SOS list
});

test("Enter asks and Shift+Enter doesn't", async () => {
  const calls = fakeFetch({ "POST /chat": reply("ok") });
  render(<ChatPanel role="parent" familyId="f1" />);
  type("What do I take?");

  fireEvent.keyDown(screen.getByRole("textbox"), { key: "Enter", shiftKey: true });
  expect(asked(calls)).toEqual([]);
  fireEvent.keyDown(screen.getByRole("textbox"), { key: "Enter" });

  expect(await screen.findByText("ok")).toBeTruthy();
  expect(asked(calls)).toHaveLength(1);
});

test("only the last messages go with each question", async () => {
  let n = 0;
  const calls = fakeFetch({ "POST /chat": () => reply(`a${++n}`) });
  render(<ChatPanel role="parent" familyId="f1" />);

  for (let i = 1; i <= 6; i++) {
    type(`q${i}`);
    fireEvent.keyDown(screen.getByRole("textbox"), { key: "Enter" });
    await screen.findByText(`a${i}`);
  }

  const last = asked(calls)[5].messages;
  expect(last).toHaveLength(MAX_HISTORY);
  expect(last[0]).toEqual({ role: "assistant", text: "a1" });
  expect(last[MAX_HISTORY - 1]).toEqual({ role: "user", text: "q6" });
});

test("an example question is asked with one tap, then the examples go away", async () => {
  const calls = fakeFetch({ ...NO_SOS, "POST /chat": reply("Amlodipine 5 mg: 2 left.") });
  render(<ChatPanel role="earner" familyId="f1" />);

  fireEvent.click(screen.getByRole("button", { name: "Which medicines are running low?" }));

  expect(await screen.findByText("Amlodipine 5 mg: 2 left.")).toBeTruthy();
  expect(asked(calls)[0].messages).toEqual([{ role: "user", text: "Which medicines are running low?" }]);
  expect(screen.queryByRole("button", { name: "What is due tonight?" })).toBeNull();
});

test("the daily limit shows the server's message and puts the question back", async () => {
  fakeFetch({ ...NO_SOS, "POST /chat": { status: 429,
    body: { detail: "That's the most questions for today. Ask again after midnight." } } });
  render(<ChatPanel role="earner" familyId="f1" />);

  type("Were any doses missed?");
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));

  expect((await screen.findByRole("alert")).textContent).toMatch(/most questions for today/);
  expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("Were any doses missed?");
  expect(screen.getByRole("log").textContent).toBe("");
});

test("other failures show a general message", async () => {
  fakeFetch({ ...NO_SOS, "POST /chat": { status: 500, body: { detail: "boom" } } });
  render(<ChatPanel role="earner" familyId="f1" />);

  type("Hi");
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Couldn't get an answer. Please try again.");
});

test("the box takes at most 500 characters and an empty question isn't sent", () => {
  const calls = fakeFetch({ ...NO_SOS });
  render(<ChatPanel role="earner" familyId="f1" />);

  expect((screen.getByRole("textbox") as HTMLTextAreaElement).maxLength).toBe(MAX_QUESTION);
  type("   ");
  fireEvent.keyDown(screen.getByRole("textbox"), { key: "Enter" });

  expect((screen.getByRole("button", { name: "Ask" }) as HTMLButtonElement).disabled).toBe(true);
  expect(asked(calls)).toEqual([]);
});

test("an emergency reply is marked so it stands out", async () => {
  fakeFetch({ "POST /chat": reply("आपके परिवार को खबर कर दी है।", "emergency") });
  render(<ChatPanel role="parent" familyId="f1" />);

  type("seene mein dard hai");
  fireEvent.click(screen.getByRole("button", { name: "पूछें · Ask" }));

  expect((await screen.findByText("आपके परिवार को खबर कर दी है।")).className).toContain("emergency");
});

const hoursAgo = (h: number) => new Date(Date.now() - h * 3_600_000).toISOString();

const sos = (over: Partial<Alert>): Alert => ({
  id: "a1", parent_id: "p1", kind: "sos", status: "open",
  details: { text: "seene mein dard hai", source: "web_chat" }, created_at: hoursAgo(1),
  acknowledged_at: null, resolution: null, ...over,
});

test("the earner's chat lists every SOS from the last 24 hours, open or handled", async () => {
  fakeFetch({ "GET /families/f1/alerts?kind=sos": { body: [
    sos({}),
    sos({ id: "a2", parent_id: "p2", status: "acknowledged", resolution: "on_it",
      details: { text: "chakkar aa raha hai", source: "telegram" }, created_at: hoursAgo(3) }),
    sos({ id: "a3", status: "acknowledged", resolution: "false_alarm",
      details: { text: "Pressed the help button in the app", source: "web_button" },
      created_at: hoursAgo(5) }),
    sos({ id: "a4", created_at: hoursAgo(30) }), // older than a day: not shown
  ] } });
  render(<ChatPanel role="earner" familyId="f1" parentNames={{ p1: "Kamla", p2: "Ramesh" }} />);

  const items = await screen.findAllByRole("listitem");
  expect(items.map((li) => li.textContent?.split(" · ").slice(1).join(" · "))).toEqual([
    "Kamla said in the chat: “seene mein dard hai” · no one has answered yet",
    "Ramesh said on Telegram: “chakkar aa raha hai” · someone is on it",
    "Kamla pressed the help button · marked as a false alarm",
  ]);
  expect(items[0].className).toBe("open");
});

test("the SOS list reloads when someone answers an alarm", async () => {
  let status: Alert["status"] = "open";
  fakeFetch({ "GET /families/f1/alerts?kind=sos": () => ({ body: [
    sos({ status, resolution: status === "open" ? null : "on_it" })] }) });
  render(<ChatPanel role="earner" familyId="f1" parentNames={{ p1: "Kamla" }} />);
  expect((await screen.findByRole("listitem")).textContent).toMatch(/no one has answered yet/);

  status = "acknowledged";
  await act(async () => { window.dispatchEvent(new Event(ALERTS_CHANGED)); });

  expect((await screen.findByText(/someone is on it/))).toBeTruthy();
});
