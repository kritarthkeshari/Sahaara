import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Medicine, Parent, Prescription } from "../types";
import MedicineList from "./MedicineList";
import MessageLog from "./MessageLog";
import TelegramConnect from "./TelegramConnect";
import TodayDoses from "./TodayDoses";

// One parent: upload a prescription, see its status, open it for review,
// and see the approved medicines.

const STATUS_TEXT: Record<Prescription["status"], string> = {
  uploaded: "Uploaded",
  extracting: "Reading…",
  needs_review: "Waiting for your review",
  approved: "Approved",
  rejected: "Rejected",
  failed: "Couldn't read: type it in",
};

type Props = { parent: Parent; onReview: (id: string) => void; onBack: () => void };

export default function ParentPage({ parent, onReview, onBack }: Props) {
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([]);
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setPrescriptions(await api<Prescription[]>(`/parents/${parent.id}/prescriptions`));
    setMedicines(await api<Medicine[]>(`/parents/${parent.id}/medicines`));
  }, [parent.id]);

  useEffect(() => {
    load().catch((e: ApiError) => setError(e.detail));
  }, [load]);

  // While a photo is being read, check again every 2 seconds.
  const busy = prescriptions.some((p) => p.status === "uploaded" || p.status === "extracting");
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => load().catch(() => {}), 2000);
    return () => clearInterval(timer);
  }, [busy, load]);

  async function upload(file: File) {
    setError(null);
    const form = new FormData();
    form.append("file", file);
    try {
      await api(`/parents/${parent.id}/prescriptions`, { form });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Upload failed");
    }
  }

  return (
    <section>
      <button className="link" onClick={onBack}>← Family</button>
      <h2>{parent.name}</h2>

      <TelegramConnect
        path={`/parents/${parent.id}/telegram-link`}
        who={parent.name}
        instructions="Send them this link; they open it in Telegram and tap Start."
      />

      <div className="split">
        <div className="card">
          <h3>Today</h3>
          <TodayDoses parent={parent} />
        </div>
        <div className="card">
          <h3>Messages on Telegram</h3>
          <MessageLog parentId={parent.id} />
        </div>
      </div>

      <div className="card">
      <h3>Prescriptions</h3>
      <label>
        Upload a prescription photo{" "}
        <input type="file" accept="image/jpeg,image/png,image/webp"
               onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
      </label>
      {error && <p role="alert">{error}</p>}
      <ul>
        {prescriptions.map((p) => (
          <li key={p.id}>
            {new Date(p.created_at).toLocaleString()} · {STATUS_TEXT[p.status]}{" "}
            {(p.status === "needs_review" || p.status === "failed") && (
              <button onClick={() => onReview(p.id)}>Review</button>
            )}
          </li>
        ))}
      </ul>

      </div>

      <div className="card">
        <h3>Medicines</h3>
        <MedicineList medicines={medicines} />
      </div>
    </section>
  );
}
