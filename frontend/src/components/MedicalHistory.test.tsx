import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { EMPTY_HISTORY, HISTORY } from "../test/history";
import MedicalHistory from "./MedicalHistory";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const GET = "GET /parents/p1/history";
const show = (isOwner = true, onMedicineStopped = () => {}, onChanged = () => {}) =>
  render(<MedicalHistory parentId="p1" isOwner={isOwner} onChanged={onChanged}
                         onMedicineStopped={onMedicineStopped} />);
const sent = (calls: ReturnType<typeof fakeFetch>, method: string) => {
  const call = calls.find((c) => c.method === method)!;
  return { path: call.path, body: call.init.body ? JSON.parse(String(call.init.body)) : null };
};

test("shows the emergency facts, conditions and medicines with since when and what for", async () => {
  fakeFetch({ [GET]: { body: HISTORY } });
  show();

  expect(await screen.findByText("Penicillin")).toBeTruthy();
  expect(screen.getByText("B+")).toBeTruthy();
  expect(screen.getByText(/0571-2400000/).getAttribute("href")).toBe("tel:05712400000");
  expect(screen.getByText(/Hard of hearing/)).toBeTruthy();
  expect(screen.getByText(/Since 2015 · about/)).toBeTruthy();
  expect(screen.getByText(/Since Jun 2015/)).toBeTruthy();
  expect(screen.getByText("For Type 2 diabetes", { selector: ".badge" })).toBeTruthy();
  // An unknown start says so, instead of passing off the reminders' start as it.
  expect(screen.getByText(/Start not recorded \(reminders since 5 Dec 2026\)/)).toBeTruthy();
});

test("no recorded allergy is never shown as 'no allergies'", async () => {
  fakeFetch({ [GET]: { body: EMPTY_HISTORY } });
  show();
  expect(await screen.findByText(/None recorded yet. Ask before/)).toBeTruthy();
});

test("a caregiver can read everything but change nothing", async () => {
  fakeFetch({ [GET]: { body: HISTORY } });
  show(false);
  await screen.findByText("Penicillin");
  expect(screen.queryAllByRole("button")).toHaveLength(0);
});

test("the earner adds a condition with only a year", async () => {
  const calls = fakeFetch({ [GET]: { body: EMPTY_HISTORY },
                            "POST /parents/p1/history": { status: 201, body: {} } });
  show();
  fireEvent.click(await screen.findByText("Add to history"));
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Asthma" } });
  fireEvent.change(screen.getByLabelText("Since: year"), { target: { value: "2010" } });
  fireEvent.click(screen.getByText("Save"));

  await waitFor(() => expect(screen.queryByText("Save")).toBeNull());
  expect(sent(calls, "POST").body).toEqual(
    { kind: "condition", title: "Asthma", since: "2010", until: "", details: "" });
});

test("a refused save keeps the form open and says why", async () => {
  fakeFetch({ [GET]: { body: EMPTY_HISTORY },
              "POST /parents/p1/history": { status: 422, body: { detail: "2999 is in the future" } } });
  show();
  fireEvent.click(await screen.findByText("Add to history"));
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Asthma" } });
  fireEvent.click(screen.getByText("Save"));

  expect(await screen.findByText("2999 is in the future")).toBeTruthy();
  expect(screen.getByLabelText("Name")).toBeTruthy();
});

test("the earner corrects an entry and a medicine's background", async () => {
  const calls = fakeFetch({ [GET]: { body: HISTORY }, "PUT /history/c1": { body: {} },
                            "PUT /medicines/m2/background": { body: {} } });
  show();
  fireEvent.click(await screen.findByLabelText("Edit Type 2 diabetes"));
  fireEvent.change(screen.getByLabelText("Since: month"), { target: { value: "08" } });
  fireEvent.click(screen.getByText("Save"));
  await waitFor(() => expect(screen.queryByText("Save")).toBeNull());
  expect(sent(calls, "PUT").body.since).toBe("2015-08");

  fireEvent.click(screen.getByLabelText("Edit Omeprazole"));
  fireEvent.change(screen.getByLabelText("For"), { target: { value: "c1" } });
  fireEvent.click(screen.getByText("Save"));
  await waitFor(() => expect(calls.some((c) => c.path === "/medicines/m2/background")).toBe(true));
  const body = calls.find((c) => c.path === "/medicines/m2/background")!.init.body;
  expect(JSON.parse(String(body))).toEqual({ taking_since: "", condition_id: "c1" });
});

test("the earner edits the key facts", async () => {
  const calls = fakeFetch({ [GET]: { body: HISTORY }, "PUT /parents/p1/health-profile": { body: {} } });
  show();
  fireEvent.click(await screen.findByText("Edit key facts"));
  fireEvent.change(screen.getByLabelText("Blood group"), { target: { value: "O-" } });
  fireEvent.click(screen.getByText("Save"));
  await waitFor(() => expect(sent(calls, "PUT").body).toEqual({ ...HISTORY.profile, blood_group: "O-" }));
});

test("deleting and stopping ask first", async () => {
  const calls = fakeFetch({ [GET]: { body: HISTORY }, "DELETE /history/a1": { status: 204 },
                            "POST /medicines/m1/stop": { body: {} } });
  const onStopped = vi.fn();
  const onChanged = vi.fn();
  show(true, onStopped, onChanged);

  fireEvent.click(await screen.findByLabelText("Delete Penicillin"));
  expect(calls.some((c) => c.method === "DELETE")).toBe(false);
  fireEvent.click(screen.getByText("Yes, delete"));
  await waitFor(() => expect(sent(calls, "DELETE").path).toBe("/history/a1"));
  await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));

  fireEvent.click(screen.getByLabelText("Stop Metformin 500 mg"));
  expect(onStopped).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Yes, stop it"));
  await waitFor(() => expect(onStopped).toHaveBeenCalled());
  expect(onChanged).toHaveBeenCalledTimes(2); // a stopped medicine changes the remedies too
  expect(screen.queryByRole("alert")).toBeNull(); // the empty 204 reply isn't an error
});
