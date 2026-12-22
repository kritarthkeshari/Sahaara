import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { asking, fromBot, fromMe, missedDose, REMINDER } from "../test/chat";
import ChatBubble, { type Line } from "./ChatBubble";

afterEach(cleanup);

function show(line: Line, busy = false) {
  const onTap = vi.fn(), onSeen = vi.fn();
  const { container } = render(<ChatBubble line={line} busy={busy} onTap={onTap} onSeen={onSeen} />);
  return { onTap, onSeen, bubble: container.firstElementChild! };
}

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

test("a reminder shows its text, the India time and its buttons", () => {
  const { onTap, bubble } = show({ message: asking() });

  expect(bubble.className).toContain("assistant");
  expect(bubble.textContent).toContain(REMINDER);
  expect(bubble.textContent).toContain("17 Dec, 08:00");
  fireEvent.click(button("ले ली ✅"));
  fireEvent.click(button("अभी नहीं"));
  expect(onTap.mock.calls).toEqual([["t:m1"], ["n:m1"]]);
});

test("a taken reminder says so and has no buttons", () => {
  show({ message: fromBot({ taken: true }) });

  expect(screen.getByText("✅ ले ली · Taken")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

test("the buttons wait while something is being sent", () => {
  show({ message: asking() }, true);

  expect(button("ले ली ✅").disabled).toBe(true);
});

test("a stored answer shows what it was understood as", () => {
  const { bubble } = show({ message: fromMe({ intent: "not_yet" }) });

  expect(bubble.className).toContain("user");
  expect(bubble.textContent).toMatch(/^अभी नहीं · Not yet/);
});

test("words typed in this browser stay, with their meaning under them", () => {
  const { bubble } = show({ role: "user", text: "le li beta", message: fromMe() });

  expect(bubble.textContent).toMatch(/^le li betaले ली ✅ · Taken/);
});

test("the assistant's answer keeps the kind of answer for its colour", () => {
  const { bubble } = show({ role: "assistant", text: "Please ask your doctor.", kind: "see_doctor" });

  expect(bubble.className).toContain("see_doctor");
  expect(bubble.textContent).toBe("Please ask your doctor.");
});

test("a missed dose can be marked as seen", () => {
  const { onSeen, bubble } = show({ message: missedDose() });

  fireEvent.click(button("I've seen it"));

  expect(onSeen).toHaveBeenCalledWith("a1");
  expect(bubble.className).not.toContain("emergency");
});

test("an open SOS stands out and can be a false alarm", () => {
  const { onSeen, bubble } = show({ message: missedDose({ kind: "sos" }) });

  expect(bubble.className).toContain("emergency");
  fireEvent.click(button("I'm on it"));
  fireEvent.click(button("False alarm"));
  expect(onSeen.mock.calls).toEqual([["a1", "on_it"], ["a1", "false_alarm"]]);
});

test.each([
  [{ seen_by: "Asha" }, "✅ Asha has seen it · 17 Dec, 09:40"],
  [{ seen_by: "Asha", resolution: "on_it" as const }, "✅ Asha is on it · 17 Dec, 09:40"],
  [{ seen_by: "Asha", resolution: "false_alarm" as const }, "✅ Asha: false alarm · 17 Dec, 09:40"],
  [{ resolution: "refilled" as const }, "✅ Refilled · 17 Dec, 09:40"],
  [{}, "✅ Someone has seen it · 17 Dec, 09:40"],
])("an answered alert says who answered: %o", (over, text) => {
  const { bubble } = show({
    message: missedDose({ status: "acknowledged", seen_at: "2026-12-17T04:10:00Z", ...over }),
  });

  expect(screen.getByText(text)).toBeTruthy();
  expect(bubble.className).not.toContain("emergency");
  expect(screen.queryByRole("button")).toBeNull();
});
