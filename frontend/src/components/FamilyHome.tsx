import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Family, Parent } from "../types";
import ChatPanel from "./ChatPanel";
import FamilyPage from "./FamilyPage";
import LabReviewScreen from "./LabReviewScreen";
import OpsPage from "./OpsPage";
import ParentPage from "./ParentPage";
import ReviewScreen from "./ReviewScreen";

// The family dashboard for the earner and caregivers: family -> parent ->
// review (a prescription or a lab report), plus the chat assistant and the Ops page (earner only; a caregiver
// has no chat, SCOPE S13). `isOwner` hides what only the earner
// may do. The API refuses those actions anyway (403), so hiding them keeps the
// screen clear; it isn't the security check.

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

  let page;
  if (tab === "ops") {
    page = <OpsPage />;
  } else if (tab === "chat" && family) {
    page = <ChatPanel role="earner" familyId={family.id}
                      parentNames={Object.fromEntries(family.parents.map((p) => [p.id, p.name]))} />;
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
      {isOwner && family && (
        <nav className="tabs">
          <button className={tab === "family" ? "active" : ""}
                  onClick={() => { setTab("family"); setParent(null); setReviewId(null); setLabReviewId(null); }}>
            Family
          </button>
          <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>Chat</button>
          <button className={tab === "ops" ? "active" : ""} onClick={() => setTab("ops")}>Ops</button>
        </nav>
      )}
      {/* A new key replays the entrance animation when the page changes. */}
      <div className="screen" key={`${tab}-${parent?.id ?? ""}-${reviewId ?? ""}-${labReviewId ?? ""}`}>
        {page}
      </div>
    </>
  );
}
