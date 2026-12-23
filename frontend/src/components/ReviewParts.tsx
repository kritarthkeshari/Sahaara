import { FileCheck, Trash2, TriangleAlert } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { apiImageUrl } from "../api";
import { Badge, Button, EmptyState, Notice } from "../ui";

// What the two review pages share (a prescription, a lab report): the photo, one card of
// fields for each thing the AI read, and what to show when there is nothing left to check.

// The API lets only these be approved or rejected.
export const canReview = (status: string) => status === "needs_review" || status === "failed";

const CLOSED: Record<string, string> = {
  approved: "This was already approved",
  rejected: "This was rejected, so nothing was saved from it",
};

// A review page keeps its address, so it can be opened again after the review.
export function NothingToReview({ status, onDone }: { status: string; onDone: () => void }) {
  return (
    <EmptyState icon={FileCheck} title={CLOSED[status] ?? "The AI is still reading the photo"}
                action={<Button onClick={onDone}>Back to the list</Button>} />
  );
}

// The photo needs the login header, so it's fetched and shown from a local URL.
export function ReviewPhoto({ path, alt }: { path: string; alt: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    apiImageUrl(path).then(setUrl).catch(() => setFailed(true));
  }, [path]);

  if (failed) return <Notice tone="warn">The photo couldn&apos;t be loaded. Check against the paper instead.</Notice>;
  if (!url) return <div className="review-photo skeleton" />;
  return (
    <figure className="review-photo">
      <a href={url} target="_blank" rel="noreferrer"><img src={url} alt={alt} /></a>
      <figcaption>Click the photo to open it full size.</figcaption>
    </figure>
  );
}

type RowProps = {
  title: string;
  note?: string; // for example the test's name as the lab printed it
  flagged: boolean; // the AI wasn't sure: highlight for a closer look
  pairs?: boolean; // the fields are short, so two go on a line even on a phone
  onRemove: () => void;
  children: ReactNode; // the fields
};

export function ReviewRow({ title, note, flagged, pairs, onRemove, children }: RowProps) {
  return (
    <li className="review-row" data-flagged={flagged}>
      <header>
        <b>{title}</b>
        {note && <span className="muted small">{note}</span>}
        {flagged && <Badge tone="warn" icon={TriangleAlert}>Check this one</Badge>}
        <Button variant="ghost" size="sm" icon={Trash2} onClick={onRemove}>Remove</Button>
      </header>
      <div className={pairs ? "form-grid pairs" : "form-grid"}>{children}</div>
    </li>
  );
}
