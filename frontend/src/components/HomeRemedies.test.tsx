import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { NO_REMEDIES, REMEDIES } from "../test/remedies";
import HomeRemedies from "./HomeRemedies";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const GET = "GET /parents/p1/remedies";
const section = () => <HomeRemedies parentId="p1" name="Sunita" />;
const tile = (title: string) => within(screen.getByText(title).closest("li")!);

test("good remedies and risky ones are in separate lists, each with its own label", async () => {
  fakeFetch({ [GET]: { body: REMEDIES } });
  render(section());

  const good = within((await screen.findByText("Good to do at home")).nextElementSibling as HTMLElement);
  const check = within(screen.getByText("Check before trying").nextElementSibling as HTMLElement);
  expect(good.getAllByText("Good to do")).toHaveLength(2);
  expect(check.queryByText("Good to do")).toBeNull();
  expect(tile("Mulethi").getByText("Avoid")).toBeTruthy();
  expect(tile("Karela juice").getByText("Ask the doctor first")).toBeTruthy();
  expect(tile("Garlic").getByText("Weak evidence")).toBeTruthy();
  expect(screen.getByText(/never instead of them/)).toBeTruthy();
});

test("a warning names what in the parent's records it's about, and links its source", async () => {
  fakeFetch({ [GET]: { body: REMEDIES } });
  render(section());

  await screen.findByText("Karela juice");
  expect(tile("Karela juice").getByText("Because of Glimepiride:")).toBeTruthy();
  const link = tile("Karela juice").getByText("MSKCC: bitter melon");
  expect(link.getAttribute("href")).toBe("https://www.mskcc.org/x");
  expect(link.getAttribute("rel")).toBe("noreferrer");
});

test("choosing one diagnosis keeps its remedies and the warnings about it", async () => {
  fakeFetch({ [GET]: { body: REMEDIES } });
  render(section());

  fireEvent.click(await screen.findByRole("button", { name: "High BP" }));
  expect(screen.getByText("Less salt")).toBeTruthy();
  expect(screen.getByText("Mulethi")).toBeTruthy(); // not a remedy for it: a warning because of it
  expect(screen.queryByText("Karela juice")).toBeNull();
  expect(screen.getByRole("button", { name: "High BP" }).getAttribute("aria-pressed")).toBe("true");

  fireEvent.click(screen.getByRole("button", { name: "All" }));
  expect(screen.getByText("Karela juice")).toBeTruthy();
});

test("what the check doesn't know is said out loud", async () => {
  fakeFetch({ [GET]: { body: REMEDIES } });
  render(section());

  expect(await screen.findByText(/no rules for Omeprazole/)).toBeTruthy();
  expect(screen.getByText(/No remedies on the list for Asthma/)).toBeTruthy();
  expect(screen.getByText(/public health pages read on 22 Dec 2026/)).toBeTruthy();
  expect(screen.getByText(/No doctor has reviewed it/)).toBeTruthy();
  expect(screen.getByText(/Blurred vision/)).toBeTruthy();
});

test("each remedy has a drawing; one without its own gets a leaf", async () => {
  fakeFetch({ [GET]: { body: REMEDIES } });
  render(section());

  const icon = (title: string) => screen.getByText(title).closest("li")!.querySelector(".empty-icon svg")!;
  await screen.findByText("Less salt");
  expect(icon("A 30-minute walk").getAttribute("class")).toContain("lucide-footprints");
  expect(icon("Mulethi").getAttribute("class")).toContain("lucide-leaf");
});

test("with no diagnosis it says how to get remedies", async () => {
  fakeFetch({ [GET]: { body: NO_REMEDIES } });
  render(section());
  expect(await screen.findByText(/Add what Sunita is diagnosed with/)).toBeTruthy();
  expect(screen.queryByRole("group")).toBeNull();
});

test("a failed check shows the error, not an empty list that looks safe", async () => {
  fakeFetch({ [GET]: { status: 404, body: { detail: "Parent not found" } } });
  render(section());
  expect((await screen.findByRole("alert")).textContent).toBe("Parent not found");
});
