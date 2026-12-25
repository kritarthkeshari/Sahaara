import { UserPlus } from "lucide-react";
import { useState } from "react";
import { ApiError } from "../api";
import { Button, ErrorNote, Field } from "../ui";

// The earner's form to add someone by name and phone number: a parent or a caregiver.

type Props = {
  who: "parent" | "caregiver";
  hint: string;
  onAdd: (person: { name: string; phone: string }) => Promise<void>;
};

export default function AddPerson({ who, hint, onAdd }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const owner = who === "parent" ? "Parent's" : "Caregiver's";

  async function add(form: HTMLFormElement) {
    const f = new FormData(form);
    setError(null);
    setSaving(true);
    try {
      await onAdd({ name: String(f.get("name")), phone: String(f.get("phone")) });
      form.reset();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : `Couldn't add the ${who}`);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="tile add-person" onSubmit={(e) => { e.preventDefault(); add(e.currentTarget); }}>
      <div className="wide">
        <h3>Add a {who}</h3>
        <p className="muted small">{hint}</p>
      </div>
      <Field label={`${owner} name`}><input name="name" required /></Field>
      <Field label={`${owner} phone number`}><input name="phone" type="tel" placeholder="+91…" required /></Field>
      <Button type="submit" variant="primary" icon={UserPlus} disabled={saving}>Add {who}</Button>
      {error && <div className="wide"><ErrorNote>{error}</ErrorNote></div>}
    </form>
  );
}
