import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ErrorBoundary } from "./ErrorBoundary";

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => {}); // React reports the error there
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function Page({ broken = false }) {
  if (broken) throw new Error("a mistake in the page");
  return <p>The page</p>;
}

test("while everything works, only the page shows", () => {
  const { container } = render(<ErrorBoundary at="/a"><Page /></ErrorBoundary>);
  expect(container.innerHTML).toBe("<p>The page</p>");
});

test("a page that can't be drawn: says so, and offers to load it again", () => {
  const reload = vi.fn();
  vi.stubGlobal("location", { ...window.location, reload });
  render(<><nav>Menu</nav><ErrorBoundary at="/a"><Page broken /></ErrorBoundary></>);

  expect(screen.getByText("This page couldn't be shown")).toBeTruthy();
  expect(screen.getByText("Menu")).toBeTruthy(); // what is around it stays
  expect(document.body.textContent).not.toContain("a mistake in the page"); // no technical words
  fireEvent.click(screen.getByRole("button", { name: "Load it again" }));
  expect(reload).toHaveBeenCalledOnce();
});

test("the parent reads it in Hindi first", () => {
  render(<ErrorBoundary at="/a" inHindi><Page broken /></ErrorBoundary>);
  expect(screen.getByText(/^यह पेज नहीं खुल पाया · /)).toBeTruthy();
  expect(screen.getByRole("button", { name: "फिर से खोलें · Load it again" })).toBeTruthy();
});

test("another page gets a fresh start, the same one doesn't", () => {
  const { rerender } = render(<ErrorBoundary at="/a"><Page broken /></ErrorBoundary>);

  rerender(<ErrorBoundary at="/a"><Page /></ErrorBoundary>);
  expect(screen.queryByText("The page")).toBeNull();

  rerender(<ErrorBoundary at="/b"><Page /></ErrorBoundary>);
  expect(screen.getByText("The page")).toBeTruthy();
});

test("if the other page is broken too, it says so there as well", () => {
  const { rerender } = render(<ErrorBoundary at="/a"><Page /></ErrorBoundary>);
  rerender(<ErrorBoundary at="/b"><Page broken /></ErrorBoundary>);
  expect(screen.getByText("This page couldn't be shown")).toBeTruthy();
});
