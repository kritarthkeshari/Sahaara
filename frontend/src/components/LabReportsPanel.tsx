import { useCallback, useEffect, useState } from "react";
import { api, apiImageUrl, ApiError } from "../api";
import type { LabReport, LabReportStatus } from "../types";

// Lab reports for one parent (SCOPE S14): upload, the list, and a Review
// button for the earner. The earner and caregivers can both upload; only the
// earner reviews and approves what the AI read. Another document (a photo or
// a PDF) is only stored and listed: the AI doesn't read it.

const STATUS_TEXT: Record<LabReportStatus, string> = {
  uploaded: "Uploaded",
  extracting: "Reading…",
  needs_review: "Waiting for your review",
  approved: "Approved",
  rejected: "Rejected",
  failed: "Couldn't read: type the values in",
  stored: "Stored (not read by the AI)",
};

// What a caregiver sees instead: the earner does these steps.
const CAREGIVER_STATUS_TEXT: Partial<Record<LabReportStatus, string>> = {
  needs_review: "Waiting for the earner to check it",
  failed: "Couldn't read it: the earner will type the values in",
};

const PHOTOS = "image/jpeg,image/png,image/webp";

type Props = { parentId: string; isOwner: boolean; onReview: (id: string) => void };

export default function LabReportsPanel({ parentId, isOwner, onReview }: Props) {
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

  const statusText = (status: LabReportStatus) =>
    (!isOwner && CAREGIVER_STATUS_TEXT[status]) || STATUS_TEXT[status];

  return (
    <div className="card">
      <h3>Lab reports</h3>
      <div className="upload-row">
        <select aria-label="What are you uploading?" value={kind}
                onChange={(e) => setKind(e.target.value as LabReport["kind"])}>
          <option value="lab_report">A lab report photo (the AI reads the values)</option>
          <option value="other">Another document, photo or PDF (only stored)</option>
        </select>
        <label>
          Upload a lab report or document{" "}
          <input type="file" accept={kind === "lab_report" ? PHOTOS : `${PHOTOS},application/pdf`}
                 onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        </label>
      </div>
      <p className="muted small">
        {isOwner
          ? "Nothing the AI reads is saved or charted until you check and approve it."
          : "The earner checks and approves what the AI reads before any value is saved."}
      </p>
      {error && <p role="alert">{error}</p>}
      {reports.length > 0 && (
        <ul className="report-list">
          {reports.map((r) => (
            <li key={r.id}>
              <span>{new Date(r.created_at).toLocaleString("en-GB")}</span>
              <span className="muted">{r.file_name}</span>
              <span>{statusText(r.status)}</span>
              {isOwner && (r.status === "needs_review" || r.status === "failed") && (
                <button onClick={() => onReview(r.id)}>Review</button>
              )}
              <button className="link" onClick={() => openFile(r.id)}>Open</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
