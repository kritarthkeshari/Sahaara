import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { Pill } from "lucide-react";
import { afterEach, expect, test, vi } from "vitest";
import { renderWithLinks } from "../test/app";
import {
  Avatar, Badge, Bilingual, Button, ButtonLink, Card, EmptyState, ErrorNote, Field, FileUpload, initials,
  Loading, Logo, Notice, PageHeader, Stat, Stats, Table, Tabs,
} from ".";

// The small parts every page is built from.

afterEach(cleanup);

test("initials: the first and last name, or one letter for one name", () => {
  expect(["Demo parent", "Sunita", "asha devi verma", "  Ravi  ", "सुनीता", ""].map(initials))
    .toEqual(["DP", "S", "AV", "R", "स", ""]);
});

test("a picture of initials is hidden from screen readers, which read the name beside it", () => {
  render(<Avatar name="Demo parent" />);
  expect(screen.getByText("DP").getAttribute("aria-hidden")).toBe("true");
});

test("a badge and a notice always have words next to their icon", () => {
  render(<><Badge tone="warn" icon={Pill}>Low</Badge><Notice tone="ok" role="status">Saved</Notice></>);
  expect(screen.getByText("Low").querySelector("svg")!.getAttribute("aria-hidden")).toBe("true");
  expect(screen.getByRole("status").textContent).toBe("Saved");
});

test("an error is read out, and without one there's nothing", () => {
  const { container, rerender } = render(<ErrorNote>{null}</ErrorNote>);
  expect(container.innerHTML).toBe("");
  rerender(<ErrorNote>Server error</ErrorNote>);
  expect(screen.getByRole("alert").textContent).toBe("Server error");
});

test("a button doesn't submit a form unless it's meant to", () => {
  const onSubmit = vi.fn((e) => e.preventDefault());
  render(
    <form onSubmit={onSubmit}>
      <Button>Cancel</Button>
      <Button type="submit" variant="primary">Save</Button>
    </form>,
  );
  fireEvent.click(screen.getByText("Cancel"));
  expect(onSubmit).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Save"));
  expect(onSubmit).toHaveBeenCalledTimes(1);
});

test("a link that looks like a button is still a link", () => {
  renderWithLinks(<><ButtonLink to="/signin" variant="primary">Sign in</ButtonLink><Logo to="/" /></>);
  const link = screen.getByRole("link", { name: "Sign in" });
  expect([link.getAttribute("href"), link.className]).toEqual(["/signin", "btn btn-primary btn-md"]);
  expect(screen.getByRole("link", { name: "CareBridge" }).getAttribute("href")).toBe("/");
});

test("a card's title is a heading, with its line and its actions", () => {
  render(<Card title="Stock" hint="Counted for you." icon={Pill} actions={<Button>Edit</Button>}>ten left</Card>);
  expect(screen.getByRole("heading", { level: 2, name: "Stock" })).toBeTruthy();
  for (const text of ["Counted for you.", "Edit", "ten left"]) expect(screen.getByText(text)).toBeTruthy();
});

test("an empty state's title is a heading only when it is the whole page", () => {
  const { rerender } = render(<EmptyState icon={Pill} title="Nothing here" action={<Button>Add one</Button>} />);
  expect(screen.queryByRole("heading")).toBeNull();
  expect(screen.getByRole("button", { name: "Add one" })).toBeTruthy();
  rerender(<EmptyState isPage icon={Pill} title="Nothing here">Look elsewhere.</EmptyState>);
  expect(screen.getByRole("heading", { level: 1, name: "Nothing here" })).toBeTruthy();
});

test("a field's label names its control; the hint isn't part of the name", () => {
  render(<Field label="Your phone" hint="With the country code."><input /></Field>);
  expect(screen.getByRole("textbox", { name: "Your phone" })).toBeTruthy();
  expect(screen.getByText("With the country code.")).toBeTruthy();
});

test("choosing a file sends it, and the same file can be chosen again", async () => {
  let finish = () => {};
  const onFile = vi.fn(() => new Promise<void>((resolve) => { finish = resolve; }));
  render(<FileUpload label="Upload a photo" hint="JPG" accept="image/jpeg" onFile={onFile} />);
  const input = screen.getByLabelText("Upload a photo") as HTMLInputElement;
  const photo = new File(["img"], "rx.jpg", { type: "image/jpeg" });

  fireEvent.change(input, { target: { files: [photo] } });
  expect(onFile).toHaveBeenCalledWith(photo);
  expect(screen.getByText("Uploading…")).toBeTruthy();
  expect(input.disabled).toBe(true); // not twice at the same time

  await act(async () => finish());
  expect(screen.getByText("Choose a file")).toBeTruthy();
  expect([input.disabled, input.value]).toEqual([false, ""]);

  fireEvent.change(input, { target: { files: [] } }); // the picker was closed without choosing
  expect(onFile).toHaveBeenCalledTimes(1);
});

test("a file that is too large is refused before anything is sent", async () => {
  const onFile = vi.fn(() => Promise.resolve());
  render(<FileUpload label="Upload a photo" hint="JPG" accept="image/jpeg" onFile={onFile} />);
  const input = screen.getByLabelText("Upload a photo") as HTMLInputElement;
  const ofSize = (bytes: number) => {
    const file = new File(["img"], "rx.jpg", { type: "image/jpeg" });
    Object.defineProperty(file, "size", { value: bytes }); // without really making 10 MB
    return file;
  };

  fireEvent.change(input, { target: { files: [ofSize(10 * 1024 * 1024 + 1)] } });
  expect(screen.getByRole("alert").textContent).toBe("This file is over 10 MB. Choose a smaller one.");
  expect(onFile).not.toHaveBeenCalled();

  await act(async () => fireEvent.change(input, { target: { files: [ofSize(10 * 1024 * 1024)] } }));
  expect(onFile).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole("alert")).toBeNull();
});

test("loading is announced", () => {
  render(<Loading lines={4} />);
  expect(screen.getByRole("status", { name: "Loading" }).children).toHaveLength(4);
});

test("a page's title is also the browser tab's", () => {
  render(<PageHeader title="People" actions={<Button>Invite</Button>}>Who helps.</PageHeader>);
  expect(screen.getByRole("heading", { level: 1, name: "People" })).toBeTruthy();
  expect(document.title).toBe("People · CareBridge");
});

test("a row of numbers can have a name", () => {
  render(<Stats label="Today"><Stat value={3} label="taken" /><Stat value={0} label="missed" /></Stats>);
  expect(within(screen.getByRole("group", { name: "Today" })).getByText("taken").previousSibling!.textContent).toBe("3");
});

test("tabs are links, and the open one is marked", () => {
  renderWithLinks(<Tabs label="Records" tabs={[
    { to: "/", end: true, label: "Today", icon: Pill }, { to: "/stock", label: "Stock", icon: Pill }]} />);
  const links = within(screen.getByRole("navigation", { name: "Records" })).getAllByRole("link");
  expect(links.map((a) => [a.textContent, a.getAttribute("href"), a.getAttribute("aria-current")]))
    .toEqual([["Today", "/", "page"], ["Stock", "/stock", null]]);
});

test("words in two languages are two pieces, each marked with its language", () => {
  render(<p><Bilingual>घर · Home</Bilingual></p>);
  expect(screen.getByText("घर").lang).toBe("hi");
  expect(screen.getByText("Home").lang).toBe("en");
  expect(screen.getByRole("paragraph").textContent).toBe("घर · Home");
  cleanup();

  render(<p><Bilingual>Only English</Bilingual></p>);
  expect(screen.getByRole("paragraph").innerHTML).toBe("Only English");
});

test("in a table, every value carries the name of its column, for the phone", () => {
  render(<Table heads={["Medicine", "Until"]} rows={[{ key: "m1", cells: [<b>Metformin</b>, "ongoing"] }]} />);
  expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Medicine", "Until"]);
  expect(screen.getByRole("cell", { name: "Metformin" }).dataset.label).toBe("Medicine");
  expect(screen.getByRole("cell", { name: "ongoing" }).dataset.label).toBe("Until");
});

test("a table without column names is a plain list of pairs", () => {
  render(<Table numbers rows={[{ key: "ok", cells: ["ok", 12] }]} />);
  expect(screen.queryByRole("columnheader")).toBeNull();
  expect(screen.getByRole("row").textContent).toBe("ok12");
  expect(screen.getByRole("cell", { name: "12" }).dataset.label).toBeUndefined();
});
