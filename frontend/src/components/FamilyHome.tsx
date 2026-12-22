import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { chime } from "../alarmSound";
import type { Family, Parent, RoleName } from "../types";
import ChatPanel from "./ChatPanel";
import FamilyPage from "./FamilyPage";
import LabReviewScreen from "./LabReviewScreen";
import OpsPage from "./OpsPage";
import ParentPage from "./ParentPage";
import ReviewScreen from "./ReviewScreen";
import { POLL_MS } from "./SosAlarm";

// The family dashboard for the earner and caregivers: family -> parent -> review (a
// prescription or a lab report), plus the chat (a caregiver reads and answers alerts
// there but can't ask the assistant) and the Ops page (earner only). `isOwner` hides
// what only the earner may do. The API refuses those actions anyway (403), so hiding
// them keeps the screen clear; it isn't the security check.

type Props = {
  familyId: string | null; // null: a new login with no family yet
  isOwner: boolean;
  onChanged: () => void; // the family changed (created, parent added): reload the roles
};

export default function FamilyHome({ familyId, isOwner, onChanged }: Props) {
  const [families, setFamilies] = useState<Family[] | null>(null);
  const [parent, setParent] = useState<Parent | null>(null);
  const [reviewId, setReviewId] = useState<string | null>(null);
  const [labReviewId, setLabReviewId] = useState<string | null>(null);
  const [tab, setTab] = useState<"family" | "chat" | "ops">("family");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Family[]>("/families")
      .then(setFamilies)
      .catch((e: ApiError) => setError(e.detail));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!families) return <p>{error ?? "Loading…"}</p>;
  const family = families.find((f) => f.id === familyId) ?? null;
  const role = isOwner ? "earner" : "caregiver";

  let page;
  if (tab === "ops") {
    page = <OpsPage />;
  } else if (tab === "chat" && family) {
    page = <ChatPanel role={role} familyId={family.id} canType={isOwner} />;
  } else if (reviewId) {
    page = <ReviewScreen prescriptionId={reviewId} onDone={() => setReviewId(null)} />;
  } else if (labReviewId) {
    page = <LabReviewScreen reportId={labReviewId} onDone={() => setLabReviewId(null)} />;
  } else if (parent) {
    page = <ParentPage parent={parent} isOwner={isOwner} onReview={setReviewId}
                       onReviewLab={setLabReviewId}
                       onBack={() => setParent(null)} />;
  } else {
    page = <FamilyPage family={family} isOwner={isOwner} onOpen={setParent}
                       onChanged={() => { load(); onChanged(); }} />;
  }

  return (
    <>
      {family && (
        <nav className="tabs">
          <button className={tab === "family" ? "active" : ""}
                  onClick={() => { setTab("family"); setParent(null); setReviewId(null); setLabReviewId(null); }}>
            Family
          </button>
          <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
            Chat{tab !== "chat" && <Unopened role={role} familyId={family.id} />}
          </button>
          {isOwner && (
            <button className={tab === "ops" ? "active" : ""} onClick={() => setTab("ops")}>Ops</button>
          )}
        </nav>
      )}
      {/* A new key replays the entrance animation when the page changes. */}
      <div className="screen" key={`${tab}-${parent?.id ?? ""}-${reviewId ?? ""}-${labReviewId ?? ""}`}>
        {page}
      </div>
    </>
  );
}

// How many messages wait in the chat, checked while the chat is closed. A new one chimes.
function Unopened({ role, familyId }: { role: RoleName; familyId: string }) {
  const [count, setCount] = useState(0);
  const last = useRef<number | null>(null); // null until the first check

  useEffect(() => {
    const check = () => {
      api<{ count: number }>(`/chat/unopened?role=${role}&family_id=${familyId}`)
        .then((found) => {
          if (last.current !== null && found.count > last.current) chime();
          last.current = found.count;
          setCount(found.count);
        })
        .catch(() => {}); // a missed check is retried on the next tick
    };
    check();
    const timer = setInterval(check, POLL_MS);
    return () => clearInterval(timer);
  }, [role, familyId]);

  return count > 0 ? <span className="count" aria-label={`${count} new`}>{count}</span> : null;
}
