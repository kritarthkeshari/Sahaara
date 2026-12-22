import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Medicine, Parent, Prescription } from "../types";
import AdherenceChart from "./AdherenceChart";
import DoctorSheet from "./DoctorSheet";
import HomeRemedies from "./HomeRemedies";
import LabReportsPanel from "./LabReportsPanel";
import LabResults from "./LabResults";
import MedicalHistory from "./MedicalHistory";
import MedicineList from "./MedicineList";
import MessageLog from "./MessageLog";
import StockPanel from "./StockPanel";
import TelegramConnect from "./TelegramConnect";
import TodayDoses from "./TodayDoses";

// One parent, for the earner and caregivers: today's doses (mark them taken), their
// chat with the bot, medical history, home remedies, the last 14 days, medicine stock,
// prescriptions, medicines, lab reports and lab results. Both can upload a prescription
// or a lab report; only the earner reviews and approves what the AI read. While Telegram
// is on, only the earner gets the parent's Start link.

const STATUS_TEXT: Record<Prescription["status"], string> = {
  uploaded: "Uploaded",
  extracting: "Reading…",
  needs_review: "Waiting for your review",
  approved: "Approved",
  rejected: "Rejected",
  failed: "Couldn't read: type it in",
};

// What a caregiver sees instead: the earner does these steps.
const CAREGIVER_STATUS_TEXT: Partial<Record<Prescription["status"], string>> = {
  needs_review: "Waiting for the earner to check it",
  failed: "Couldn't read it: the earner will type it in",
};

type Props = {
  parent: Parent;
  isOwner: boolean;
  onReview: (id: string) => void;
  onReviewLab: (id: string) => void;
  onBack: () => void;
};

export default function ParentPage({ parent, isOwner, onReview, onReviewLab, onBack }: Props) {
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([]);
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  // Counts stopped medicines: a new key makes the doses and stock load again.
  const [stopped, setStopped] = useState(0);
  // Counts edits to the medical history: the home remedies are checked again.
  const [historyEdits, setHistoryEdits] = useState(0);
  const [sheet, setSheet] = useState(false); // the doctor visit sheet is open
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

  const statusText = (status: Prescription["status"]) =>
    (!isOwner && CAREGIVER_STATUS_TEXT[status]) || STATUS_TEXT[status];

  if (sheet) return <DoctorSheet parent={parent} onBack={() => setSheet(false)} />;

  return (
    <section>
      <button className="link" onClick={onBack}>← Family</button>
      <div className="page-head">
        <h2>{parent.name}</h2>
        <button className="primary" onClick={() => setSheet(true)}>🩺 Doctor visit sheet</button>
      </div>

      {isOwner && (
        <TelegramConnect
          path={`/parents/${parent.id}/telegram-link`}
          who={parent.name}
          instructions="Send them this link; they open it in Telegram and tap Start."
        />
      )}

      <div className="split">
        <div className="card">
          <h3>Today</h3>
          <TodayDoses key={stopped} parent={parent} confirmLabel={isOwner ? "Mark taken" : "I gave it"} />
        </div>
        <div className="card">
          <h3>Reminders and replies</h3>
          <MessageLog parentId={parent.id} />
        </div>
      </div>

      <MedicalHistory parentId={parent.id} isOwner={isOwner}
                      onChanged={() => setHistoryEdits((n) => n + 1)}
                      onMedicineStopped={() => { setStopped((n) => n + 1); load().catch(() => {}); }} />

      <div className="split even">
        <div className="card">
          <h3>Last 14 days</h3>
          <AdherenceChart parentId={parent.id} />
        </div>
        <StockPanel key={stopped} parentId={parent.id} canEdit />
      </div>

      <HomeRemedies parentId={parent.id} name={parent.name} version={historyEdits} />

      <div className="card">
        <h3>Prescriptions</h3>
        <label>
          Upload a prescription photo{" "}
          <input type="file" accept="image/jpeg,image/png,image/webp"
                 onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        </label>
        {!isOwner && (
          <p className="muted small">The earner checks and approves what the AI reads before any reminder changes.</p>
        )}
        {error && <p role="alert">{error}</p>}
        <ul>
          {prescriptions.map((p) => (
            <li key={p.id}>
              {new Date(p.created_at).toLocaleString("en-GB")} · {statusText(p.status)}{" "}
              {isOwner && (p.status === "needs_review" || p.status === "failed") && (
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

      <LabReportsPanel parentId={parent.id} isOwner={isOwner} onReview={onReviewLab} />
      <LabResults parentId={parent.id} />
    </section>
  );
}
