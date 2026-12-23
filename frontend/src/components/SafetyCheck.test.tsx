import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { PrescriptionCheck } from "../types";
import SafetyCheck, { stopIds, stopsByDefault } from "./SafetyCheck";

// How the check works together with the review is in ReviewScreen.test.tsx.

afterEach(cleanup);

const current = (id: string, status: PrescriptionCheck["current"][number]["status"]) =>
  ({ id, name: id, strength: null, status, matched: null, changes: status === "changed" ? ["strength: 2.5 mg → 5 mg"] : [] });

const CHECK: PrescriptionCheck = {
  allergies: [], warnings: [],
  current: [current("Same", "same"), current("Changed", "changed"), current("Missing", "missing")],
};

const show = (check: PrescriptionCheck, over = {}) => render(
  <SafetyCheck check={check} choices={{}} confirmed={false} onChoose={() => {}} onConfirm={() => {}} {...over} />,
);

test("a medicine is stopped by default only when the new prescription has it too", () => {
  expect(CHECK.current.map(stopsByDefault)).toEqual([true, true, false]);
  expect(stopIds(CHECK, {})).toEqual(["Same", "Changed"]);
  expect(stopIds(CHECK, { Same: false, Missing: true })).toEqual(["Changed", "Missing"]); // the earner's own ticks
});

test("each medicine says how it compares, and a tick is passed on", () => {
  const onChoose = vi.fn();
  show(CHECK, { onChoose });
  expect(screen.getByText("Also on the new prescription, unchanged.")).toBeTruthy();
  expect(screen.getByText(/strength: 2.5 mg → 5 mg/)).toBeTruthy();
  expect(screen.getByText(/Did the doctor stop it/)).toBeTruthy();

  fireEvent.click(screen.getByLabelText("Stop the old Missing"));
  expect(onChoose).toHaveBeenCalledWith("Missing", true);
});

test("an allergy match is an alert with a box to tick; no match is never called safe", () => {
  const onConfirm = vi.fn();
  const warning = { medicine: "Amoxicillin", allergy: "Penicillin", reason: "Both are penicillins" };
  show({ ...CHECK, allergies: ["Penicillin"], warnings: [warning] }, { onConfirm });
  expect(screen.getByRole("alert").textContent).toContain("Both are penicillins.");
  fireEvent.click(screen.getByLabelText("I checked this with the doctor"));
  expect(onConfirm).toHaveBeenCalledWith(true);
  cleanup();

  show({ ...CHECK, allergies: ["Penicillin"] });
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("No match found with the recorded allergies (Penicillin).")).toBeTruthy();
  expect(screen.getByText(/No match doesn't mean a medicine is safe/)).toBeTruthy();
});
