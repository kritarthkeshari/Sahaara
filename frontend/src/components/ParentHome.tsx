import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { DoseEvent, Parent, Slot } from "../types";
import ChatPanel from "./ChatPanel";
import ParentHistory from "./ParentHistory";
import { canConfirm, doseTime } from "./TodayDoses";

// The parent's own screen (parent login, SCOPE S10): the help button, the chat where
// reminders come and get answered (S19), today's medicines with one big "I took it"
// button per time of day, consent, and their medical history (S15, read-only).
// Hindi first with English beside it, big text and big buttons on purpose.
// A parent can only reach their own records; the API checks that on every call.

const SLOTS: { slot: Slot; text: string }[] = [
  { slot: "morning", text: "सुबह · Morning" },
  { slot: "afternoon", text: "दोपहर · Afternoon" },
  { slot: "night", text: "रात · Night" },
];

// Seconds between pressing the help button and the alert going out, so a
// mistaken press can be cancelled (false alarms ring everyone's phone).
export const CANCEL_SECONDS = 5;

const SOMETHING_WRONG = "कुछ गड़बड़ हुई · Something went wrong";

export default function ParentHome({ parentId, familyId }: { parentId: string; familyId: string }) {
  const [parent, setParent] = useState<Parent | null>(null);
  const [doses, setDoses] = useState<DoseEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    const found = await api<Parent>(`/parents/${parentId}`);
    setParent(found);
    // No consent, no doses (the worker makes none), so there's nothing to ask for.
    setDoses(found.consent_status === "granted"
      ? await api<DoseEvent[]>(`/parents/${parentId}/dose-events`)
      : []);
  }, [parentId]);

  useEffect(() => {
    load().catch((e: ApiError) => setError(e.detail));
    const timer = setInterval(() => load().catch(() => {}), 60_000);
    return () => clearInterval(timer);
  }, [load]);

  async function save(action: () => Promise<unknown>) {
    setError(null);
    setSaving(true);
    try {
      await action();
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : SOMETHING_WRONG);
    } finally {
      setSaving(false);
    }
  }

  const answerConsent = (granted: boolean) =>
    save(() => api(`/parents/${parentId}/consent`, { json: { granted } }));

  // One tap marks every due medicine of that time of day as taken.
  const takeAll = (due: DoseEvent[]) => save(async () => {
    for (const dose of due) await api(`/dose-events/${dose.id}/confirm`, { method: "POST" });
  });

  if (!parent) return <p>{error ?? "Loading…"}</p>;
  const granted = parent.consent_status === "granted";
  return (
    <section className="parent-home">
      <h2>नमस्ते, {parent.name} 🙏</h2>
      <HelpButton parentId={parentId} />
      {error && <p role="alert">{error}</p>}
      {!granted && (
        <ConsentCard refused={parent.consent_status === "refused"} saving={saving}
                     onAnswer={answerConsent} />
      )}
      {/* An answer in the chat can mark doses taken or, with STOP, end the reminders. */}
      <ChatPanel role="parent" familyId={familyId} canType={granted}
                 onChanged={() => { load().catch(() => {}); }} />
      {granted && (
        <Today doses={doses} saving={saving} onTake={takeAll} onStop={() => answerConsent(false)} />
      )}
      {/* Their own records don't depend on saying yes to reminders. */}
      <ParentHistory parentId={parentId} />
    </section>
  );
}

function HelpButton({ parentId }: { parentId: string }) {
  const [countdown, setCountdown] = useState<number | null>(null); // seconds left
  const [sentAt, setSentAt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Tick once a second. At the last tick the alert is sent; Cancel stops it.
  useEffect(() => {
    if (countdown === null) return;
    const timer = setTimeout(() => {
      if (countdown > 1) {
        setCountdown(countdown - 1);
        return;
      }
      setCountdown(null);
      api(`/parents/${parentId}/sos`, { method: "POST" })
        .then(() => setSentAt(new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })))
        .catch((e) => setError(e instanceof ApiError ? e.detail : SOMETHING_WRONG));
    }, 1000);
    return () => clearTimeout(timer);
  }, [countdown, parentId]);

  if (countdown !== null) {
    return (
      <div className="help-box counting" role="alert">
        <p className="big-text">
          {countdown} सेकंड में परिवार को खबर जाएगी · Asking your family for help in {countdown}…
        </p>
        <button className="big" onClick={() => setCountdown(null)}>रद्द करें · Cancel</button>
      </div>
    );
  }
  return (
    <div className="help-box">
      <button className="big help"
              onClick={() => { setSentAt(null); setError(null); setCountdown(CANCEL_SECONDS); }}>
        🆘 मदद चाहिए <small>I need help</small>
      </button>
      {sentAt && (
        <p className="notice" role="status">
          आपके परिवार को खबर कर दी है ({sentAt})। तकलीफ़ ज़्यादा हो तो 112 पर कॉल करें। ·
          Your family has been told. If it gets worse, call 112.
        </p>
      )}
      {error && (
        <p role="alert">
          {error} — कृपया परिवार को या 112 पर फ़ोन करें · Please call your family or 112.
        </p>
      )}
    </div>
  );
}

type TodayProps = {
  doses: DoseEvent[];
  saving: boolean;
  onTake: (due: DoseEvent[]) => void;
  onStop: () => void;
};

function Today({ doses, saving, onTake, onStop }: TodayProps) {
  const [askStop, setAskStop] = useState(false);
  const groups = SLOTS
    .map(({ slot, text }) => ({ slot, text, doses: doses.filter((d) => d.slot === slot) }))
    .filter((g) => g.doses.length > 0);

  return (
    <>
      <h3>आज की दवाई · Today's medicines</h3>
      {groups.length === 0 && <p className="big-text">आज कोई दवाई नहीं · No medicines today</p>}
      <div className="slots">
        {groups.map((g) => {
          const at = doseTime(g.doses[0].scheduled_at);
          const due = g.doses.filter((d) => d.status !== "taken" && canConfirm(d));
          let footer;
          if (due.length > 0) {
            footer = (
              <button className="big take" disabled={saving} onClick={() => onTake(due)}>
                ✅ ले ली <small>I took it</small>
              </button>
            );
          } else if (g.doses.every((d) => d.status === "taken")) {
            footer = <p className="slot-done">✅ ले ली · Taken</p>;
          } else if (g.doses.some((d) => d.status === "scheduled")) {
            footer = <p className="muted">बाद में · Later, at {at}</p>;
          } else {
            footer = <p className="muted">नहीं ली · Not taken</p>;
          }
          return (
            <article key={g.slot} className="card slot-card">
              <h4>{g.text} <span className="muted">{at}</span></h4>
              <ul className="slot-medicines">
                {g.doses.map((d) => (
                  <li key={d.id}>
                    {d.status === "taken" ? "✅ " : ""}{d.medicine_name} {d.strength}
                  </li>
                ))}
              </ul>
              {footer}
            </article>
          );
        })}
      </div>
      <p className="small muted">
        {askStop ? (
          <>
            रिमाइंडर बंद करें? · Stop the reminders?{" "}
            <button disabled={saving} onClick={onStop}>हाँ, बंद करें · Yes, stop</button>{" "}
            <button onClick={() => setAskStop(false)}>नहीं · No</button>
          </>
        ) : (
          <button className="link" onClick={() => setAskStop(true)}>रिमाइंडर बंद करें · Stop reminders</button>
        )}
      </p>
    </>
  );
}

type ConsentProps = { refused: boolean; saving: boolean; onAnswer: (granted: boolean) => void };

function ConsentCard({ refused, saving, onAnswer }: ConsentProps) {
  // The same question as the consent message (backend message_texts.py), including
  // where the data is kept, so the parent knows before saying yes.
  return (
    <article className="card consent-card">
      <h3>दवाई की याद दिलाएँ? · Medicine reminders?</h3>
      <p className="big-text">
        आपके परिवार ने आपके लिए दवाई की याद दिलाने वाले संदेश चालू किए हैं। आपकी जानकारी
        सिंगापुर के एक सर्वर पर रखी जाती है। क्या आप ये संदेश पाना चाहते हैं? आप इन्हें कभी भी
        बंद कर सकते हैं।
      </p>
      <p className="muted">
        Your family has set up medicine reminders for you. Your information is kept on a server
        in Singapore. Would you like to receive these reminders? You can turn them off at any time.
      </p>
      {refused && <p className="notice">अभी रिमाइंडर बंद हैं · Reminders are off right now.</p>}
      <div className="choices-row">
        <button className="big take" disabled={saving} onClick={() => onAnswer(true)}>हाँ · Yes</button>
        <button className="big" disabled={saving} onClick={() => onAnswer(false)}>नहीं · No</button>
      </div>
    </article>
  );
}
