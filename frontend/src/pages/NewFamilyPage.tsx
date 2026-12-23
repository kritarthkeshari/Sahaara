import { useState } from "react";
import { useNavigate } from "react-router";
import { api, ApiError } from "../api";
import { useSession } from "../session";
import { Button, ErrorNote, Field, Logo, usePageTitle } from "../ui";

// The first page for a login with no family yet. Creating one makes them its earner.
export default function NewFamilyPage() {
  usePageTitle("Set up your family");
  const { reload, signOut } = useSession();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function create(form: FormData) {
    setError(null);
    setSaving(true);
    try {
      await api("/families", { json: { name: form.get("family"), owner_name: form.get("owner") } });
      await reload(); // the new role, which StartPage then opens
      navigate("/start");
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Something went wrong");
      setSaving(false);
    }
  }

  return (
    <main className="solo">
      <Logo to="/" />
      <form className="card" onSubmit={(e) => { e.preventDefault(); create(new FormData(e.currentTarget)); }}>
        <h1>Set up your family</h1>
        <p className="muted">
          You become the earner: you add your parent, check what the AI reads and invite caregivers.
        </p>
        <div className="form-stack">
          <Field label="Family name"><input name="family" required /></Field>
          <Field label="Your name"><input name="owner" autoComplete="name" required /></Field>
          <Button type="submit" variant="primary" disabled={saving}>Create</Button>
        </div>
        <ErrorNote>{error}</ErrorNote>
      </form>
      <Button variant="ghost" onClick={signOut}>Sign out</Button>
    </main>
  );
}
