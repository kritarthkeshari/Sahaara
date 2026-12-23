import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { HISTORY } from "../test/history";
import { EntryForm, FactsForm, MedicineForm, PartialDateInput } from "./HistoryForms";

// The forms on their own: what each one sends. MedicalHistory.test.tsx has them in the page.

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const done = () => ({ onSaved: vi.fn(), onCancel: vi.fn() });
const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const save = () => fireEvent.click(screen.getByText("Save"));
const bodyOf = (call: { init: RequestInit }) => JSON.parse(String(call.init.body));

test("a date is a year, with a month only if they remember it", () => {
  const seen: string[] = [];
  function Example() {
    const [value, setValue] = useState("");
    return <PartialDateInput label="Since" value={value} onChange={(v) => { seen.push(v); setValue(v); }} />;
  }
  render(<Example />);
  const month = screen.getByLabelText("Since: month") as HTMLSelectElement;

  expect(month.disabled).toBe(true); // a month without a year means nothing
  type("Since: year", "2015");
  expect(month.disabled).toBe(false);
  type("Since: month", "03");
  type("Since: year", ""); // no year, so the month goes too
  expect(seen).toEqual(["2015", "2015-03", ""]);
});

test("a new entry is sent with the kind that was chosen", async () => {
  const calls = fakeFetch({ "POST /parents/p1/history": { status: 201, body: {} } });
  const { onSaved, onCancel } = done();
  render(<EntryForm parentId="p1" entry={null} onSaved={onSaved} onCancel={onCancel} />);

  type("What is it?", "past_medicine");
  type("Name", "Ramipril");
  type("Since: year", "2018");
  type("Until (leave empty if it continues): year", "2019");
  save();

  await waitFor(() => expect(onSaved).toHaveBeenCalled());
  expect(bodyOf(calls[0])).toEqual(
    { kind: "past_medicine", title: "Ramipril", since: "2018", until: "2019", details: "" });
});

test("a correction starts from what was written, and can't change the kind", async () => {
  const calls = fakeFetch({ "PUT /history/a1": { body: {} } });
  const { onSaved, onCancel } = done();
  const allergy = HISTORY.entries.find((e) => e.id === "a1")!;
  render(<EntryForm parentId="p1" entry={allergy} onSaved={onSaved} onCancel={onCancel} />);

  expect(screen.queryByLabelText("What is it?")).toBeNull();
  expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("Penicillin");
  type("Notes", "Rash and swelling");
  save();

  await waitFor(() => expect(onSaved).toHaveBeenCalled());
  expect(bodyOf(calls[0])).toEqual(
    { title: "Penicillin", since: "", until: "", details: "Rash and swelling" });
});

test("a key fact that is emptied is sent as unknown, not as an empty text or a 0", async () => {
  const calls = fakeFetch({ "PUT /parents/p1/health-profile": { body: {} } });
  const { onSaved, onCancel } = done();
  render(<FactsForm parentId="p1" profile={HISTORY.profile} onSaved={onSaved} onCancel={onCancel} />);

  type("Blood group", "");
  type("Birth year", "");
  save();

  await waitFor(() => expect(onSaved).toHaveBeenCalled());
  expect(bodyOf(calls[0])).toMatchObject(
    { blood_group: null, birth_year: null, doctor_name: "Dr. Example" });
});

test("a medicine can be linked to what it is for, and unlinked again", async () => {
  const calls = fakeFetch({ "PUT /medicines/m1/background": { body: {} } });
  const { onSaved, onCancel } = done();
  const conditions = HISTORY.entries.filter((e) => e.kind === "condition");
  render(<MedicineForm medicine={HISTORY.medicines[0]} conditions={conditions}
                       onSaved={onSaved} onCancel={onCancel} />);

  expect(screen.getByText("Metformin 500 mg")).toBeTruthy();
  type("For", "");
  save();

  await waitFor(() => expect(onSaved).toHaveBeenCalled());
  expect(bodyOf(calls[0])).toEqual({ taking_since: "2015-06", condition_id: null });
});

test("Save can't be pressed twice, and a failure gives it back with the reason", async () => {
  fakeFetch({ "PUT /history/a1": { status: 422, body: { detail: "The end is before the start" } } });
  const { onSaved, onCancel } = done();
  const allergy = HISTORY.entries.find((e) => e.id === "a1")!;
  render(<EntryForm parentId="p1" entry={allergy} onSaved={onSaved} onCancel={onCancel} />);
  const button = screen.getByText("Save") as HTMLButtonElement;

  save();
  expect(button.disabled).toBe(true);
  expect(await screen.findByText("The end is before the start")).toBeTruthy();
  expect(button.disabled).toBe(false);
  expect(onSaved).not.toHaveBeenCalled();
});

test("Cancel sends nothing", () => {
  const calls = fakeFetch({});
  const { onSaved, onCancel } = done();
  render(<EntryForm parentId="p1" entry={null} onSaved={onSaved} onCancel={onCancel} />);

  type("Name", "Asthma");
  fireEvent.click(screen.getByText("Cancel"));
  expect(onCancel).toHaveBeenCalled();
  expect(calls).toHaveLength(0);
});
