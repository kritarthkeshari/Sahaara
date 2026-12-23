import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { FAMILY, renderWithLinks, sentTo } from "../test/app";
import { fakeFetch } from "../test/fakeFetch";
import ParentsPanel from "./ParentsPanel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("lists each parent with their number, and links to their records", () => {
  renderWithLinks(<ParentsPanel family={FAMILY} isOwner={false} onAdded={() => {}} />);

  expect(screen.getByRole("link", { name: "Sunita" }).getAttribute("href")).toBe("/family/f1/parents/p1");
  expect(screen.getByText("+919800000002")).toBeTruthy();
  expect(screen.getByText("Reminders on")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull(); // a caregiver can't add one
});

test("the earner adds a parent to this family", async () => {
  const calls = fakeFetch({ "POST /families/f1/parents": { status: 201, body: {} } });
  const onAdded = vi.fn();
  renderWithLinks(<ParentsPanel family={{ ...FAMILY, parents: [] }} isOwner onAdded={onAdded} />);
  expect(screen.getByText("No parents yet.")).toBeTruthy();

  fireEvent.change(screen.getByLabelText("Parent's name"), { target: { value: "Ramesh" } });
  fireEvent.change(screen.getByLabelText("Parent's phone number"), { target: { value: "+919800000004" } });
  fireEvent.click(screen.getByRole("button", { name: "Add parent" }));

  await waitFor(() => expect(onAdded).toHaveBeenCalledTimes(1));
  expect(sentTo(calls, "POST", "/families/f1/parents")).toEqual({ name: "Ramesh", phone: "+919800000004" });
});
