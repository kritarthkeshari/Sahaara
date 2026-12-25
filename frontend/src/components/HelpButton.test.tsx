import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fakeFetch, keyOf, NO_NETWORK } from "../test/fakeFetch";
import HelpButton, { CANCEL_SECONDS, PAUSE_SECONDS, TRIES } from "./HelpButton";

// The button waits CANCEL_SECONDS before alerting. Fake timers jump through the
// countdown one second at a time.
beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function tick(seconds: number) {
  for (let i = 0; i < seconds; i++) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
  }
}

const helpButton = () => screen.getByRole("button", { name: "मदद चाहिए · I need help" });

test("a mistaken press can be cancelled", async () => {
  const calls = fakeFetch({ "POST /parents/p1/sos": { status: 201, body: {} } });
  render(<HelpButton parentId="p1" />);

  fireEvent.click(helpButton());
  expect(screen.getByRole("alert").textContent).toContain(`help in ${CANCEL_SECONDS}…`);
  fireEvent.click(screen.getByText("रद्द करें · Cancel"));
  await tick(CANCEL_SECONDS + 1);

  expect(calls).toEqual([]);
  expect(helpButton()).toBeTruthy();
});

test("if not cancelled, the help request goes to the family after the countdown", async () => {
  const calls = fakeFetch({ "POST /parents/p1/sos": { status: 201, body: {} } });
  render(<HelpButton parentId="p1" />);

  fireEvent.click(helpButton());
  await tick(CANCEL_SECONDS - 1);
  expect(calls).toEqual([]); // still counting
  await tick(1);

  expect(await screen.findByText(/Your family has been told/)).toBeTruthy();
  expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(["POST /parents/p1/sos"]);
  expect(helpButton()).toBeTruthy(); // ready to be pressed again
});

test("a lost connection: it tries again by itself, as the same request", async () => {
  let tries = 0;
  const calls = fakeFetch({ "POST /parents/p1/sos": () => {
    tries += 1;
    return tries < TRIES ? NO_NETWORK() : { status: 201, body: {} };
  } });
  render(<HelpButton parentId="p1" />);

  fireEvent.click(helpButton());
  await tick(CANCEL_SECONDS);
  // While it tries, nobody has to wait for it to get help.
  expect(screen.getByRole("status").textContent).toMatch(/don't wait for this: call 112/);
  expect((screen.getByRole("button", { name: "भेज रहे हैं… · Sending…" }) as HTMLButtonElement).disabled).toBe(true);
  await tick(PAUSE_SECONDS * (TRIES - 1));

  expect(await screen.findByText(/Your family has been told/)).toBeTruthy();
  expect(calls).toHaveLength(TRIES);
  expect(new Set(calls.map(keyOf)).size).toBe(1); // so it can't become three alarms
});

test("if every try fails, it says to call instead", async () => {
  const calls = fakeFetch({ "POST /parents/p1/sos": { status: 500, body: { detail: "Server error" } } });
  render(<HelpButton parentId="p1" />);

  fireEvent.click(helpButton());
  await tick(CANCEL_SECONDS + PAUSE_SECONDS * (TRIES - 1));

  expect(await screen.findByText(/Please call your family or 112/)).toBeTruthy();
  expect(screen.queryByText(/Your family has been told/)).toBeNull();
  expect(calls).toHaveLength(TRIES);
  expect(helpButton()).toBeTruthy(); // and it can be pressed again
});

test("a refusal isn't tried again: the answer would be the same", async () => {
  const calls = fakeFetch({ "POST /parents/p1/sos": { status: 403, body: { detail: "Not your record" } } });
  render(<HelpButton parentId="p1" />);

  fireEvent.click(helpButton());
  await tick(CANCEL_SECONDS);

  expect((await screen.findByRole("alert")).textContent).toMatch(/Not your record .*call your family or 112/);
  expect(calls).toHaveLength(1);
});
