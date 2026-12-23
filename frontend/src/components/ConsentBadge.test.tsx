import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import ConsentBadge from "./ConsentBadge";

afterEach(cleanup);

test.each([
  ["granted", "Reminders on"],
  ["pending", "Waiting for consent"],
  ["refused", "Reminders off"],
  ["something new", "something new"], // shown as it is, never as a yes
])("%s reads as %s", (status, text) => {
  render(<ConsentBadge status={status} />);
  expect(screen.getByText(text)).toBeTruthy();
});
