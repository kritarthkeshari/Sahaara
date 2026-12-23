import { fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { address, closeApp, openApp, pageTitle } from "../../test/app";

// The public pages, which anyone can read.

afterEach(closeApp);

const PAGES = ["/", "/features", "/how-it-works", "/safety"];
const main = () => screen.getByRole("main");

test("the first page tells the story and leads into the app", async () => {
  openApp("/", { signedIn: false });
  await pageTitle("Care that reaches home, on time.");

  expect(screen.getByText("Reminders reach home")).toBeTruthy();
  expect(screen.getByText("One chat for everything")).toBeTruthy();
  expect(screen.getByText("You approve what the AI reads")).toBeTruthy();
  fireEvent.click(screen.getByText("See how it works"));
  expect(address()).toBe("/how-it-works");
});

test.each(PAGES)("%s ends with the way to the demo family", async (path) => {
  openApp(path, { signedIn: false });

  const links = screen.getAllByRole("link", { name: "Try the demo family" });
  expect(links.every((a) => a.getAttribute("href") === "/signin")).toBe(true);
});

test.each(PAGES)("%s claims no numbers, and doesn't mention Telegram", (path) => {
  openApp(path, { signedIn: false });

  // The only digits are the clock times in the drawings and the emergency number.
  const text = main().textContent!.replace(/\d{2}:\d{2}/g, "").replace(/\b112\b/g, "");
  expect(text).not.toMatch(/\d/);
  expect(document.body.textContent).not.toMatch(/telegram/i); // it's switched off
});

test.each(["/", "/features"])("the drawings of the app on %s are only decoration", (path) => {
  openApp(path, { signedIn: false });

  const drawings = [...main().querySelectorAll(".mock")];
  expect(drawings.length).toBeGreaterThan(0);
  for (const drawing of drawings) {
    expect(drawing.getAttribute("aria-hidden")).toBe("true");
    expect(drawing.querySelector("a, button, input")).toBeNull(); // nothing to press by mistake
  }
});

test("Safety says what the app can't do", async () => {
  openApp("/safety", { signedIn: false });

  expect(screen.getByRole("heading", { name: "What it can't do" })).toBeTruthy();
  expect(screen.getByText(/It hasn't been tried by a real family yet/)).toBeTruthy();
});
