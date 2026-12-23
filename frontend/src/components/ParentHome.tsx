import { BellRing, Check, CircleCheck, Moon, Pill, Sun, Sunrise, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { doseTime } from "../time";
import type { DoseEvent, Parent, Slot } from "../types";
import { Bilingual, Button, Card, ErrorNote, Loading, Notice } from "../ui";
import ChatPanel from "./ChatPanel";
import { canConfirm } from "./TodayDoses";

// The parent's own first page (parent login, SCOPE S10): today's medicines with one big
// "I took it" button per time of day, the chat where reminders come and get answered
// (S19), and the question whether they want reminders at all. The help button is above it
// on every page (ParentLayout). Hindi first with English beside it, big text and big
// buttons on purpose. A parent can only reach their own records; the API checks that on
// every call.

const SLOTS: { slot: Slot; text: string; icon: LucideIcon }[] = [
  { slot: "morning", text: "सुबह · Morning", icon: Sunrise },
  { slot: "afternoon", text: "दोपहर · Afternoon", icon: Sun },
  { slot: "night", text: "रात · Night", icon: Moon },
];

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
      setError(e instanceof ApiError ? e.detail : "कुछ गड़बड़ हुई · Something went wrong");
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

  if (!parent) return error ? <ErrorNote>{error}</ErrorNote> : <Loading />;
  const granted = parent.consent_status === "granted";
  return (
    <>
      <ErrorNote>{error}</ErrorNote>
      <div className="parent-columns">
        {granted
          ? <Today doses={doses} saving={saving} onTake={takeAll} onStop={() => answerConsent(false)} />
          : <ConsentCard refused={parent.consent_status === "refused"} saving={saving} onAnswer={answerConsent} />}
        {/* An answer in the chat can mark doses taken or, with STOP, end the reminders. */}
        <ChatPanel role="parent" familyId={familyId} canType={granted}
                   onChanged={() => { load().catch(() => {}); }} />
      </div>
    </>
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
  const slots = SLOTS
    .map((s) => ({ ...s, doses: doses.filter((d) => d.slot === s.slot) }))
    .filter((s) => s.doses.length > 0);

  return (
    <Card title={<Bilingual>आज की दवाई · Today's medicines</Bilingual>} icon={Pill}>
      {slots.length === 0 && <p className="muted"><Bilingual>आज कोई दवाई नहीं · No medicines today</Bilingual></p>}
      <ul className="slots">
        {slots.map(({ slot, text, icon: Icon, doses: inSlot }) => (
          <li key={slot} className="tile slot">
            <header>
              <Icon aria-hidden="true" />
              <h3>{text}</h3>
              <time>{doseTime(inSlot[0].scheduled_at)}</time>
            </header>
            <ul>
              {inSlot.map((d) => (
                <li key={d.id}>
                  {d.status === "taken" && <CircleCheck aria-label="ले ली · Taken" />}
                  {`${d.medicine_name} ${d.strength ?? ""}`.trim()}
                </li>
              ))}
            </ul>
            <SlotAnswer doses={inSlot} saving={saving} onTake={onTake} />
          </li>
        ))}
      </ul>
      <div className="actions last">
        {askStop ? (
          <>
            <b>रिमाइंडर बंद करें? · Stop the reminders?</b>
            <Button disabled={saving} onClick={onStop}>हाँ, बंद करें · Yes, stop</Button>
            <Button onClick={() => setAskStop(false)}>नहीं · No</Button>
          </>
        ) : (
          <Button variant="ghost" onClick={() => setAskStop(true)}>रिमाइंडर बंद करें · Stop reminders</Button>
        )}
      </div>
    </Card>
  );
}

// Under one time of day: the button while something is due, or how it went.
function SlotAnswer({ doses, saving, onTake }: Pick<TodayProps, "doses" | "saving" | "onTake">) {
  const due = doses.filter((d) => d.status !== "taken" && canConfirm(d));
  if (due.length > 0) {
    return (
      <Button variant="primary" size="lg" icon={Check} disabled={saving} onClick={() => onTake(due)}>
        ले ली · I took it
      </Button>
    );
  }
  if (doses.every((d) => d.status === "taken")) {
    return <p className="slot-done"><CircleCheck aria-hidden="true" />ले ली · Taken</p>;
  }
  if (doses.some((d) => d.status === "scheduled")) {
    return <p className="muted"><Bilingual>{`बाद में · Later, at ${doseTime(doses[0].scheduled_at)}`}</Bilingual></p>;
  }
  return <p className="muted">नहीं ली · Not taken</p>;
}

type ConsentProps = { refused: boolean; saving: boolean; onAnswer: (granted: boolean) => void };

function ConsentCard({ refused, saving, onAnswer }: ConsentProps) {
  // The same question as the consent message (backend message_texts.py), including
  // where the data is kept, so the parent knows before saying yes.
  return (
    <Card title={<Bilingual>दवाई की याद दिलाएँ? · Medicine reminders?</Bilingual>} icon={BellRing}>
      <p>
        आपके परिवार ने आपके लिए दवाई की याद दिलाने वाले संदेश चालू किए हैं। आपकी जानकारी
        सिंगापुर के एक सर्वर पर रखी जाती है। क्या आप ये संदेश पाना चाहते हैं? आप इन्हें कभी भी
        बंद कर सकते हैं।
      </p>
      <p className="muted">
        Your family has set up medicine reminders for you. Your information is kept on a server
        in Singapore. Would you like to receive these reminders? You can turn them off at any time.
      </p>
      {refused && <Notice tone="warn"><Bilingual>अभी रिमाइंडर बंद हैं · Reminders are off right now.</Bilingual></Notice>}
      <div className="actions even">
        <Button variant="primary" size="lg" disabled={saving} onClick={() => onAnswer(true)}>हाँ · Yes</Button>
        <Button size="lg" disabled={saving} onClick={() => onAnswer(false)}>नहीं · No</Button>
      </div>
    </Card>
  );
}
