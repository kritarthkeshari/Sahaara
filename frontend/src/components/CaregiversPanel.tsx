import { useCallback, useContext, useEffect, useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import { TelegramOn } from "../telegram";
import type { Member } from "../types";

// Who is in the family: the earner and the caregivers, and whether each has signed
// in yet (alerts show in the app's chat, so only those who did can see them). The
// earner invites a caregiver by phone number; their login links when that number
// signs in for the first time. The Telegram column shows only while Telegram is on.

type Props = { familyId: string; isOwner: boolean };

export default function CaregiversPanel({ familyId, isOwner }: Props) {
  const telegramOn = useContext(TelegramOn);
  const [members, setMembers] = useState<Member[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Member[]>(`/families/${familyId}/members`)
      .then(setMembers)
      .catch((e: ApiError) => setError(e.detail));
  }, [familyId]);

  useEffect(() => {
    load();
  }, [load]);

  async function invite(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget; // React clears currentTarget after the first await
    const f = new FormData(form);
    setError(null);
    try {
      await api(`/families/${familyId}/caregivers`, { json: { name: f.get("name"), phone: f.get("phone") } });
      form.reset();
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Couldn't add the caregiver");
    }
  }

  return (
    <section className="card">
      <h3>Family members</h3>
      {members && (
        <table>
          <thead>
            <tr>
              <th>Name</th><th>Role</th><th>Phone</th><th>Signed in</th>
              {telegramOn && <th>Telegram alerts</th>}
            </tr>
          </thead>
          <tbody>
            {members.map((m) => (
              <tr key={m.id}>
                <td>{m.name}</td>
                <td>{m.role === "owner" ? "Earner" : "Caregiver"}</td>
                <td>{m.phone}</td>
                <td>{m.has_login ? "Yes" : <span className="muted">Invited, not yet</span>}</td>
                {telegramOn && (
                  <td>
                    {m.telegram_connected
                      ? <span className="badge ok">Connected</span>
                      : <span className="badge warn">Not connected</span>}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {isOwner && (
        <form className="inline-form" onSubmit={invite}>
          <h4>Add a caregiver</h4>
          <p className="muted small">
            Someone near your parent. They can record refills, mark doses given and upload
            prescriptions; only you approve what the AI reads.
          </p>
          <label>Name <input name="name" required /></label>{" "}
          <label>Phone number <input name="phone" placeholder="+91…" required /></label>{" "}
          <button className="primary">Add caregiver</button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
