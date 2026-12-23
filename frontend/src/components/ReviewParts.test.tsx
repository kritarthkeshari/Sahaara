import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { canReview, NothingToReview, ReviewPhoto, ReviewRow } from "./ReviewParts";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("only what the API still accepts can be reviewed", () => {
  const all = ["uploaded", "extracting", "needs_review", "approved", "rejected", "failed"];
  expect(all.filter(canReview)).toEqual(["needs_review", "failed"]);
});

test.each([
  ["approved", "This was already approved"],
  ["rejected", "This was rejected, so nothing was saved from it"],
  ["extracting", "The AI is still reading the photo"],
])("with nothing to check (%s) it says why and leads back", (status, text) => {
  const onDone = vi.fn();
  render(<NothingToReview status={status} onDone={onDone} />);

  expect(screen.getByText(text)).toBeTruthy();
  fireEvent.click(screen.getByText("Back to the list"));
  expect(onDone).toHaveBeenCalled();
});

test("the photo is fetched with the login, and opens full size", async () => {
  vi.stubGlobal("URL", { ...URL, createObjectURL: () => "blob:photo" });
  const calls = fakeFetch({ "GET /prescriptions/rx1/file": { body: null } });
  render(<ReviewPhoto path="/prescriptions/rx1/file" alt="Prescription photo" />);

  const photo = await screen.findByAltText("Prescription photo");
  expect(photo.closest("a")!.getAttribute("href")).toBe("blob:photo");
  expect(calls).toHaveLength(1);
});

test("a photo that can't be loaded says to check against the paper", async () => {
  fakeFetch({ "GET /prescriptions/rx1/file": { status: 404, body: { detail: "Not found" } } });
  render(<ReviewPhoto path="/prescriptions/rx1/file" alt="Prescription photo" />);

  expect(await screen.findByText(/Check against the paper instead/)).toBeTruthy();
});

test("a row the AI wasn't sure about says so in words, not only in yellow", () => {
  const onRemove = vi.fn();
  const row = (flagged: boolean) =>
    <ReviewRow title="Medicine 1" note="as printed" flagged={flagged} onRemove={onRemove}>fields</ReviewRow>;
  const { rerender } = render(row(true));
  expect(screen.getByText("Check this one")).toBeTruthy();
  expect(screen.getByRole("listitem").dataset.flagged).toBe("true");
  fireEvent.click(screen.getByText("Remove"));
  expect(onRemove).toHaveBeenCalled();

  rerender(row(false));
  expect(screen.queryByText("Check this one")).toBeNull();
});
