import { ExternalLink, FileText } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, apiImageUrl, ApiError } from "../api";
import { whenText } from "../time";
import type { LabReport, LabReportStatus } from "../types";
import { Badge, Button, ButtonLink, Card, ErrorNote, Field, FileUpload, type Tone } from "../ui";

// Lab reports for one parent (SCOPE S14): upload, the list, and a Review
// button for the earner. The earner and caregivers can both upload; only the
// earner reviews and approves what the AI read. Another document (a photo or
// a PDF) is only stored and listed: the AI doesn't read it.

const STATUS: Record<LabReportStatus, { tone: Tone; text: string }> = {
  uploaded: { tone: "info", text: "Uploaded" },
  extracting: { tone: "info", text: "Reading…" },
  needs_review: { tone: "warn", text: "Waiting for your review" },
  approved: { tone: "ok", text: "Approved" },
  rejected: { tone: "neutral", text: "Rejected" },
  failed: { tone: "bad", text: "Couldn't read: type the values in" },
  stored: { tone: "neutral", text: "Stored (not read by the AI)" },
};

// What a caregiver sees instead: the earner does these steps.
const CAREGIVER_TEXT: Partial<Record<LabReportStatus, string>> = {
  needs_review: "Waiting for the earner to check it",
  failed: "Couldn't read it: the earner will type the values in",
};

const PHOTOS = "image/jpeg,image/png,image/webp";

type Props = {
  parentId: string;
  isOwner: boolean;
  reviewPath: string; // the address of the review pages; a report's id goes after it
};

export default function LabReportsPanel({ parentId, isOwner, reviewPath }: Props) {
  const [reports, setReports] = useState<LabReport[]>([]);
  const [kind, setKind] = useState<LabReport["kind"]>("lab_report");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setReports(await api<LabReport[]>(`/parents/${parentId}/lab-reports`));
  }, [parentId]);

  useEffect(() => {
    load().catch((e: ApiError) => setError(e.detail));
  }, [load]);

  // While a report is being read, check again every 2 seconds.
  const busy = reports.some((r) => r.status === "uploaded" || r.status === "extracting");
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => load().catch(() => {}), 2000);
    return () => clearInterval(timer);
  }, [busy, load]);

  async function upload(file: File) {
    setError(null);
    const form = new FormData();
    form.append("file", file);
    form.append("kind", kind);
    try {
      await api(`/parents/${parentId}/lab-reports`, { form });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Upload failed");
    }
  }

  // The file needs the login header, so it is fetched and shown from a local
  // URL. The tab is opened on the click itself: one opened after waiting for
  // the download would be blocked as a pop-up.
  async function openFile(id: string) {
    setError(null);
    const tab = window.open("", "_blank");
    try {
      const url = await apiImageUrl(`/lab-reports/${id}/file`);
      if (tab) tab.location.href = url;
    } catch {
      tab?.close();
      setError("Couldn't open the file");
    }
  }

  const isReport = kind === "lab_report";
  return (
    <Card title="Lab reports" icon={FileText} hint={isOwner
      ? "Nothing the AI reads is saved or charted until you check and approve it."
      : "The earner checks and approves what the AI reads before any value is saved."}>
      <div className="upload-choice">
        <Field label="What are you uploading?">
          <select value={kind} onChange={(e) => setKind(e.target.value as LabReport["kind"])}>
            <option value="lab_report">A lab report photo (the AI reads it)</option>
            <option value="other">Another document (only stored)</option>
          </select>
        </Field>
        <FileUpload label="Upload a lab report or document"
                    hint={isReport ? "JPG, PNG or WebP" : "JPG, PNG, WebP or PDF"}
                    accept={isReport ? PHOTOS : `${PHOTOS},application/pdf`} onFile={upload} />
      </div>
      <ErrorNote>{error}</ErrorNote>
      {reports.length > 0 && (
        <ul className="rows">
          {reports.map((r) => {
            const { tone, text } = STATUS[r.status];
            return (
              <li key={r.id} className="row">
                <div>
                  <b>{r.file_name}</b>
                  <small>{whenText(r.created_at)}</small>
                </div>
                <Badge tone={tone}>{(!isOwner && CAREGIVER_TEXT[r.status]) || text}</Badge>
                <Button icon={ExternalLink} onClick={() => openFile(r.id)}>Open</Button>
                {isOwner && (r.status === "needs_review" || r.status === "failed") && (
                  <ButtonLink to={`${reviewPath}/${r.id}`} variant="primary">Review</ButtonLink>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
