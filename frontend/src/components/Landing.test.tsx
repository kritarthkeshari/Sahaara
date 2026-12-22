import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import Landing from "./Landing";

afterEach(cleanup);

test("tells the story and puts the sign-in at the end", () => {
  render(<Landing><p>the sign-in form</p></Landing>);

  expect(screen.getByRole("heading", { level: 2, name: /Care that reaches home/ })).toBeTruthy();
  expect(screen.getByText("Reminders reach home")).toBeTruthy();
  expect(screen.getByText("One chat for everything")).toBeTruthy();
  expect(screen.getByText("You approve what the AI reads")).toBeTruthy();
  // The demo button jumps to the sign-in section, which holds the children.
  const start = screen.getByText("Try the demo family");
  expect(start.getAttribute("href")).toBe("#start");
  expect(screen.getByText("the sign-in form").closest("#start")).toBeTruthy();
});

test("the decorative phone is hidden from screen readers", () => {
  const { container } = render(<Landing><p /></Landing>);
  expect(container.querySelector(".scene")?.getAttribute("aria-hidden")).toBe("true");
});

test("makes no claims with numbers of users or results", () => {
  const { container } = render(<Landing><p /></Landing>);
  // Only clock times in the demo messages may contain digits.
  const text = (container.textContent ?? "").replace(/\d{1,2}:\d{2}/g, "").replace(/0\d/g, "");
  expect(text).not.toMatch(/\d/);
});

test("doesn't mention Telegram, which is switched off", () => {
  const { container } = render(<Landing><p /></Landing>);
  expect(container.textContent).not.toMatch(/telegram/i);
});
