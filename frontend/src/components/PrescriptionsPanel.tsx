import { ScanText } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { whenText } from "../time";
import type { Prescription } from "../types";
import { Badge, ButtonLink, Card, ErrorNote, FileUpload, type Tone } from "../ui";

// Prescriptions of one parent: upload a photo, see how far each one is, and (the earner
// only) go to the page where what the AI read is checked. A caregiver can upload one too.

const PHOTOS = "image/jpeg,image/png,image/webp";

const STATUS: Record<Prescription["status"], { tone: Tone; text: string }> = {
  uploaded: { tone: "info", text: "Uploaded" },
  extracting: { tone: "info", text: "Reading…" },
  needs_review: { tone: "warn", text: "Waiting for your review" },
  approved: { tone: "ok", text: "Approved" },
  rejected: { tone: "neutral", text: "Rejected" },
  failed: { tone: "bad", text: "Couldn't read: type it in" },
};

// What a caregiver sees instead: the earner does these steps.
const CAREGIVER_TEXT: Partial<Record<Prescription["status"], string>> = {
  needs_review: "Waiting for the earner to check it",
  failed: "Couldn't read it: the earner will type it in",
};

type Props = {
  parentId: string;
  isOwner: boolean;
  reviewPath: string; // the address of the review pages; a prescription's id goes after it
};

export default function PrescriptionsPanel({ parentId, isOwner, reviewPath }: Props) {
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setPrescriptions(await api<Prescription[]>(`/parents/${parentId}/prescriptions`));
  }, [parentId]);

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
      await api(`/parents/${parentId}/prescriptions`, { form });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Upload failed");
    }
  }

  return (
    <Card title="Prescriptions" icon={ScanText} hint={isOwner
      ? "The AI reads the photo. No reminder changes until you check and approve it."
      : "The earner checks and approves what the AI reads before any reminder changes."}>
      <FileUpload label="Upload a prescription photo" hint="JPG, PNG or WebP" accept={PHOTOS} onFile={upload} />
      <ErrorNote>{error}</ErrorNote>
      {prescriptions.length > 0 && (
        <ul className="rows">
          {prescriptions.map((p) => {
            const { tone, text } = STATUS[p.status];
            return (
              <li key={p.id} className="row">
                <div>
                  <b>Prescription</b>
                  <small>{whenText(p.created_at)}</small>
                </div>
                <Badge tone={tone}>{(!isOwner && CAREGIVER_TEXT[p.status]) || text}</Badge>
                {isOwner && (p.status === "needs_review" || p.status === "failed") && (
                  <ButtonLink to={`${reviewPath}/${p.id}`} variant="primary">Review</ButtonLink>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
