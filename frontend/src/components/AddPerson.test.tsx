import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { ApiError } from "../api";
import AddPerson from "./AddPerson";

afterEach(cleanup);

const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;

function fill(who: string, name: string, phone: string) {
  fireEvent.change(field(`${who}'s name`), { target: { value: name } });
  fireEvent.change(field(`${who}'s phone number`), { target: { value: phone } });
  fireEvent.click(screen.getByRole("button", { name: `Add ${who.toLowerCase()}` }));
}

test("sends the name and the number, then empties the form for the next one", async () => {
  const onAdd = vi.fn(async () => {});
  render(<AddPerson who="caregiver" hint="Someone near your parent." onAdd={onAdd} />);
  expect(screen.getByText("Someone near your parent.")).toBeTruthy();

  fill("Caregiver", "Asha", "+919800000003");

  expect(onAdd).toHaveBeenCalledWith({ name: "Asha", phone: "+919800000003" });
  await waitFor(() => expect(field("Caregiver's name").value).toBe(""));
});

test("a refusal says why and keeps what was typed", async () => {
  const onAdd = vi.fn(async () => { throw new ApiError(409, "This number is already in the family"); });
  render(<AddPerson who="parent" hint="" onAdd={onAdd} />);

  fill("Parent", "Sunita", "+919800000002");

  expect((await screen.findByRole("alert")).textContent).toBe("This number is already in the family");
  expect(field("Parent's phone number").value).toBe("+919800000002");
});

test("an empty form isn't sent", () => {
  const onAdd = vi.fn(async () => {});
  render(<AddPerson who="parent" hint="" onAdd={onAdd} />);

  fireEvent.click(screen.getByRole("button", { name: "Add parent" }));

  expect(onAdd).not.toHaveBeenCalled();
});
