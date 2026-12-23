import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { resetSound } from "../alarmSound";
import { ALERTS_CHANGED } from "../alerts";
import { answer, asking, fromBot, fromMe, missedDose, REMINDER } from "../test/chat";
import { FakeAudioContext } from "../test/fakeAudio";
import { fakeFetch, type Recorded } from "../test/fakeFetch";
import type { ChatMessage, RoleName } from "../types";
import ChatPanel, { MAX_HISTORY, MAX_QUESTION, merge } from "./ChatPanel";

afterEach(() => {
  cleanup();
  resetSound();
  FakeAudioContext.last = null;
  vi.unstubAllGlobals();
});

// The route for the bot's messages, which every chat loads.
const messages = (role: RoleName, body: ChatMessage[] = []) =>
  ({ [`GET /chat/messages?role=${role}&family_id=f1`]: { body } });

const chat = (role: RoleName, over: Partial<Parameters<typeof ChatPanel>[0]> = {}) =>
  render(<ChatPanel role={role} familyId="f1" canType={role !== "caregiver"} {...over} />);

const sent = (calls: Recorded[], path: string) =>
  calls.filter((c) => c.method === "POST" && c.path === path)
    .map((c) => c.init.body && JSON.parse(String(c.init.body)));

const box = () => screen.getByRole("textbox") as HTMLTextAreaElement;

function type(text: string, press = true) {
  fireEvent.change(box(), { target: { value: text } });
  if (press) fireEvent.keyDown(box(), { key: "Enter" });
}

// --- Questions for the assistant (S13) ------------------------------------------------------

test("a question goes to the API with the role and family, and the answer is shown", async () => {
  const calls = fakeFetch({ ...messages("parent"),
                            "POST /chat": { body: answer("Metformin 500 mg, at 9 pm.") } });
  const onChanged = vi.fn();
  chat("parent", { onChanged });

  type("  Raat ko kaunsi dawai hai?  ", false);
  fireEvent.click(screen.getByRole("button", { name: "भेजें · Send" }));

  expect(await screen.findByText("Metformin 500 mg, at 9 pm.")).toBeTruthy();
  expect(sent(calls, "/chat")).toEqual([{ role: "parent", family_id: "f1",
    messages: [{ role: "user", text: "Raat ko kaunsi dawai hai?" }] }]);
  expect(onChanged).not.toHaveBeenCalled(); // a question changes nothing
});

test("Enter sends and Shift+Enter doesn't", async () => {
  const calls = fakeFetch({ ...messages("parent"), "POST /chat": { body: answer("ok") } });
  chat("parent");
  type("What do I take?", false);

  fireEvent.keyDown(box(), { key: "Enter", shiftKey: true });
  expect(sent(calls, "/chat")).toEqual([]);
  fireEvent.keyDown(box(), { key: "Enter" });

  expect(await screen.findByText("ok")).toBeTruthy();
  expect(sent(calls, "/chat")).toHaveLength(1);
});

test("only the last questions and answers go with each question", async () => {
  let n = 0;
  const calls = fakeFetch({ ...messages("parent", [fromBot()]),
                            "POST /chat": () => ({ body: answer(`a${++n}`) }) });
  chat("parent");
  await screen.findByText(REMINDER);

  for (let i = 1; i <= 6; i++) {
    type(`q${i}`);
    await screen.findByText(`a${i}`);
  }

  const last = sent(calls, "/chat")[5].messages;
  expect(last).toHaveLength(MAX_HISTORY);
  expect(last[0]).toEqual({ role: "assistant", text: "a1" }); // the bot's reminder isn't in it
  expect(last[MAX_HISTORY - 1]).toEqual({ role: "user", text: "q6" });
});

test("an example question is asked with one tap, then the examples go away", async () => {
  const calls = fakeFetch({ ...messages("earner"),
                            "POST /chat": { body: answer("Amlodipine 5 mg: 2 left.") } });
  chat("earner");

  fireEvent.click(await screen.findByRole("button", { name: "Which medicines are running low?" }));

  expect(await screen.findByText("Amlodipine 5 mg: 2 left.")).toBeTruthy();
  expect(sent(calls, "/chat")[0].messages).toEqual([
    { role: "user", text: "Which medicines are running low?" }]);
  expect(screen.queryByRole("button", { name: "What is due tonight?" })).toBeNull();
});

test("the daily limit shows the server's message and puts the words back", async () => {
  fakeFetch({ ...messages("earner"), "POST /chat": { status: 429,
    body: { detail: "That's the most questions for today. Ask again after midnight." } } });
  chat("earner");

  type("Were any doses missed?");

  expect((await screen.findByRole("alert")).textContent).toMatch(/most questions for today/);
  expect(box().value).toBe("Were any doses missed?");
  expect(screen.getByRole("log").textContent).toBe("No messages yet.");
});

test("a server error shows a general message", async () => {
  fakeFetch({ ...messages("earner"), "POST /chat": { status: 500, body: { detail: "boom" } } });
  chat("earner");

  type("Hi");

  expect((await screen.findByRole("alert")).textContent).toBe("That didn't work. Please try again.");
});

test("the box takes at most 500 characters and an empty message isn't sent", () => {
  const calls = fakeFetch(messages("earner"));
  chat("earner");

  expect(box().maxLength).toBe(MAX_QUESTION);
  type("   ");

  expect((screen.getByRole("button", { name: "Ask" }) as HTMLButtonElement).disabled).toBe(true);
  expect(sent(calls, "/chat")).toEqual([]);
});

// --- Reminders and replies (S19) ------------------------------------------------------------

const TAKEN = [fromBot({ taken: true }), fromMe(), fromBot({ id: "m9", kind: "ack", text: "धन्यवाद!" })];

test("tapping 'I took it' under a reminder answers it", async () => {
  let now: ChatMessage[] = [asking()];
  const calls = fakeFetch({
    "GET /chat/messages?role=parent&family_id=f1": () => ({ body: now }),
    "POST /chat/tap": () => ({ body: (now = TAKEN) }),
  });
  const onChanged = vi.fn();
  chat("parent", { onChanged });

  fireEvent.click(await screen.findByRole("button", { name: "ले ली" }));

  expect(await screen.findByText("धन्यवाद!")).toBeTruthy();
  expect(screen.getByText("ले ली · Taken", { selector: ".done" })).toBeTruthy(); // under the reminder
  expect(screen.queryByRole("button", { name: "ले ली" })).toBeNull();
  expect(sent(calls, "/chat/tap")).toEqual([{ role: "parent", family_id: "f1", data: "t:m1" }]);
  expect(onChanged).toHaveBeenCalledTimes(1); // the parent's screen reloads today's medicines
});

test("a typed reply keeps the words, shows what they meant, and isn't sent as history", async () => {
  let now: ChatMessage[] = [asking()];
  const replies = [
    answer("", { reply: null, kind: "reply", message_id: "me1", messages: TAKEN }),
    answer("Metformin at 9 pm.", { messages: TAKEN }),
  ];
  const calls = fakeFetch({
    "GET /chat/messages?role=parent&family_id=f1": () => ({ body: now }),
    "POST /chat": () => {
      now = TAKEN;
      return { body: replies.shift() };
    },
  });
  const onChanged = vi.fn();
  chat("parent", { onChanged });
  await screen.findByText(REMINDER);

  type("le li beta");

  expect(await screen.findByText("धन्यवाद!")).toBeTruthy();
  const typed = screen.getByText("le li beta");
  expect(typed.textContent).toContain("ले ली · Taken");
  expect(document.querySelectorAll(".bubble.me")).toHaveLength(1); // one line, not two
  expect(onChanged).toHaveBeenCalledTimes(1);

  type("raat ko kya lena hai?");
  await screen.findByText("Metformin at 9 pm.");
  expect(sent(calls, "/chat")[1].messages).toEqual([{ role: "user", text: "raat ko kya lena hai?" }]);
});

test("a check already on its way doesn't bring an answered reminder's buttons back", async () => {
  const response = (body: unknown) => ({ ok: true, status: 200, json: async () => body });
  let checks = 0;
  let finishOldCheck = () => {};
  vi.stubGlobal("fetch", vi.fn((url: string) => {
    if (url.endsWith("/chat/tap")) return Promise.resolve(response(TAKEN));
    checks += 1;
    if (checks === 1) return Promise.resolve(response([asking()]));
    if (checks > 2) return new Promise(() => {}); // later checks never answer here
    return new Promise((resolve) => { finishOldCheck = () => resolve(response([asking()])); });
  }));
  chat("parent", { pollMs: 20 });
  const button = await screen.findByRole("button", { name: "ले ली" });
  await waitFor(() => expect(checks).toBeGreaterThan(1)); // the second one is slow

  fireEvent.click(button);
  await screen.findByText("धन्यवाद!");
  await act(async () => finishOldCheck());

  expect(screen.getByText("ले ली · Taken", { selector: ".done" })).toBeTruthy(); // under the reminder
  expect(screen.queryByRole("button", { name: "ले ली" })).toBeNull();
});

test("a parent who hasn't said yes sees the chat only if something is in it", async () => {
  let now: ChatMessage[] = [];
  const calls = fakeFetch({ "GET /chat/messages?role=parent&family_id=f1": () => ({ body: now }) });
  const { container } = chat("parent", { canType: false, pollMs: 20 });
  await waitFor(() => expect(calls.length).toBeGreaterThan(1));
  expect(container.textContent).toBe("");

  now = [fromBot({ kind: "ack", text: "Asha ने आपका संदेश देख लिया है।" })]; // after their SOS

  expect(await screen.findByText("Asha ने आपका संदेश देख लिया है।")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
  // The note doesn't tell them to type, because there is nowhere to type.
  expect(screen.getByText(/Reminders are off/)).toBeTruthy();
  expect(screen.queryByText(/type to answer or ask/)).toBeNull();
});

test("the chat is checked at once when the parent says yes", async () => {
  let now: ChatMessage[] = [];
  const calls = fakeFetch({ "GET /chat/messages?role=parent&family_id=f1": () => ({ body: now }) });
  const { rerender } = chat("parent", { canType: false, pollMs: 60_000 });
  await waitFor(() => expect(calls).toHaveLength(1));

  now = [fromBot({ kind: "ack", text: "धन्यवाद!" })]; // the bot's answer to their yes
  rerender(<ChatPanel role="parent" familyId="f1" canType pollMs={60_000} />);

  expect(await screen.findByText("धन्यवाद!")).toBeTruthy(); // long before the next check
  expect(screen.getByText(/type to answer or ask/)).toBeTruthy();
});

// --- Alerts for the family ------------------------------------------------------------------

test("the earner marks a missed dose as seen from the chat", async () => {
  let alert = missedDose();
  const calls = fakeFetch({
    "GET /chat/messages?role=earner&family_id=f1": () => ({ body: [alert] }),
    "POST /alerts/a1/acknowledge": () => {
      alert = missedDose({ status: "acknowledged", seen_by: "Rahul" });
      return { body: {} };
    },
  });
  const reloads = vi.fn();
  window.addEventListener(ALERTS_CHANGED, reloads);
  chat("earner");

  fireEvent.click(await screen.findByRole("button", { name: "I've seen it" }));

  expect(await screen.findByText("Rahul has seen it")).toBeTruthy();
  expect(sent(calls, "/alerts/a1/acknowledge")).toHaveLength(1);
  expect(reloads).toHaveBeenCalledTimes(1); // the alerts list on the page reloads too
  window.removeEventListener(ALERTS_CHANGED, reloads);
});

test("a caregiver reads and answers alerts but has no box to type in", async () => {
  fakeFetch(messages("caregiver", [missedDose({ kind: "low_stock" })]));

  chat("caregiver");

  expect(await screen.findByRole("button", { name: "I've seen it" })).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button", { name: "What is due tonight?" })).toBeNull();
});

test("an SOS answered on the alarm shows here at once", async () => {
  let alert = missedDose({ kind: "sos" });
  fakeFetch({ "GET /chat/messages?role=earner&family_id=f1": () => ({ body: [alert] }) });
  chat("earner");
  await screen.findByRole("button", { name: "I'm on it" });

  alert = missedDose({ kind: "sos", status: "acknowledged", resolution: "on_it", seen_by: "Asha" });
  await act(async () => { window.dispatchEvent(new Event(ALERTS_CHANGED)); });

  expect(await screen.findByText("Asha is on it")).toBeTruthy();
});

// --- Checking for new messages --------------------------------------------------------------

test("a new message appears by itself with a chime; the first ones are silent", async () => {
  vi.stubGlobal("AudioContext", FakeAudioContext);
  let now: ChatMessage[] = [fromBot({ id: "old", text: "Good morning" })];
  const calls = fakeFetch({ "GET /chat/messages?role=parent&family_id=f1": () => ({ body: now }) });
  chat("parent", { pollMs: 20 });
  fireEvent.pointerDown(await screen.findByText("Good morning")); // any click allows sound
  await waitFor(() => expect(calls.length).toBeGreaterThan(2));
  expect(FakeAudioContext.last!.tones).toEqual([]);

  now = [...now, asking()];

  expect(await screen.findByText(REMINDER)).toBeTruthy();
  expect(FakeAudioContext.last!.tones).toEqual([660, 880]); // once, not on every check
});

test("a check that fails is tried again", async () => {
  let up = false;
  fakeFetch({ "GET /chat/messages?role=earner&family_id=f1": () =>
    (up ? { body: [missedDose()] } : { status: 502, body: {} }) });
  chat("earner", { pollMs: 20 });
  expect(screen.getByText("Loading…")).toBeTruthy();

  up = true;

  expect(await screen.findByText(/Missed dose/)).toBeTruthy();
});

test("merge updates lines in place and adds new ones at the end", () => {
  const question = { role: "user" as const, text: "What is due tonight?" };
  const shown = [{ message: asking() }, question, { message: fromMe(), role: "user" as const, text: "le li" }];
  const added = fromBot({ id: "m9" });

  const merged = merge(shown, [fromBot({ taken: true }), fromMe({ intent: "not_yet" }), added]);

  expect(merged.map((l) => l.message?.id)).toEqual(["m1", undefined, "me1", "m9"]);
  expect(merged[0].message!.taken).toBe(true);
  expect(merged[1]).toBe(question);
  expect(merged[2]).toMatchObject({ text: "le li", message: { intent: "not_yet" } });
  // A line too old for the server's list stays on the screen as it was.
  expect(merge(shown, [added])[0].message!.id).toBe("m1");
});
