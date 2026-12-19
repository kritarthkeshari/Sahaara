import { useState } from "react";
import { api, ApiError } from "../api";
import type { Family, Parent } from "../types";
import AlertsPanel from "./AlertsPanel";
import ParentCard from "./ParentCard";
import TelegramConnect from "./TelegramConnect";

// Create the family (first visit), add parents, and open a parent.

type Props = { families: Family[]; onChanged: () => void; onOpen: (p: Parent) => void };

export default function FamilyPage({ families, onChanged, onOpen }: Props) {
  const [error, setError] = useState<string | null>(null);
  const family = families[0];

  async function submit(path: string, json: unknown) {
    setError(null);
    try {
      await api(path, { json });
      onChanged();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Something went wrong");
    }
  }

  if (!family) {
    return (
      <form className="card" onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        submit("/families", { name: f.get("family"), owner_name: f.get("owner") });
      }}>
        <h2>Set up your family</h2>
        <label>Family name <input name="family" required /></label>{" "}
        <label>Your name <input name="owner" required /></label>{" "}
        <button>Create</button>
        {error && <p role="alert">{error}</p>}
      </form>
    );
  }

  return (
    <section>
      <h2>{family.name}</h2>
      <AlertsPanel familyId={family.id} parents={family.parents} />
      <TelegramConnect
        path={`/families/${family.id}/telegram-link`}
        who="You"
        instructions="Open this link and tap Start to get family alerts on Telegram."
      />
      <h3>Parents</h3>
      {family.parents.length === 0 && <p className="muted">No parents yet. Add one below.</p>}
      <div className="grid">
        {family.parents.map((p) => <ParentCard key={p.id} parent={p} onOpen={onOpen} />)}
      </div>
      {family.role === "owner" && (
        <form className="card" onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          submit(`/families/${family.id}/parents`, { name: f.get("name"), phone: f.get("phone") });
        }}>
          <h3>Add a parent</h3>
          <label>Name <input name="name" required /></label>{" "}
          <label>Phone number <input name="phone" placeholder="+91…" required /></label>{" "}
          <button className="primary">Add</button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
