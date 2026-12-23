import {
  ClipboardList, Droplet, Hospital, Pill, Scissors, Stethoscope, TriangleAlert, type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatPartial, isCurrent, isoDay, medicineName } from "../history";
import type { HistoryEntry, MedicalHistory } from "../types";
import { Bilingual, Button, Card, ErrorNote, Loading, Notice } from "../ui";
import { Fact, PhoneLink } from "./MedicalHistory";

// The parent's own medical history (SCOPE S15), to show at a clinic. Read-only: the
// family writes it. Hindi first with English beside it, like the rest of the parent's
// pages; names and notes stay as typed. It has a page of its own, so health details
// aren't on screen until the parent opens it.

const NOT_RECORDED = "पता नहीं · Not recorded";

const since = (date: string | null) => (date ? `${formatPartial(date)} से · since ${formatPartial(date)}` : null);

function period(e: HistoryEntry): string | null {
  if (!e.until) return since(e.since);
  if (!e.since || e.since === e.until) return formatPartial(e.until);
  return `${formatPartial(e.since)} – ${formatPartial(e.until)}`;
}

export default function ParentHistory({ parentId }: { parentId: string }) {
  const [history, setHistory] = useState<MedicalHistory | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api<MedicalHistory>(`/parents/${parentId}/history`)
      .then(setHistory)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "कुछ गड़बड़ हुई · Something went wrong"));
  }, [parentId]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) {
    return (
      <div className="stack">
        <ErrorNote>{error}</ErrorNote>
        <Button size="lg" onClick={load}>फिर से कोशिश करें · Try again</Button>
      </div>
    );
  }
  if (!history) return <Loading lines={6} />;

  const { profile, entries, medicines } = history;
  const allergies = entries.filter((e) => e.kind === "allergy" && !e.until);
  const current = medicines.filter((m) => isCurrent(m, isoDay(new Date())));
  const ofKind = (kind: HistoryEntry["kind"]) => entries.filter((e) => e.kind === kind);

  return (
    <div className="stack">
      <Card title={<Bilingual>मेरी सेहत की जानकारी · My medical history</Bilingual>} icon={ClipboardList}
            hint={<Bilingual>डॉक्टर को यह दिखाएँ · Show this to the doctor</Bilingual>}>
        <div className={allergies.length ? "allergies has" : "allergies"}>
          <h3>{allergies.length > 0 && <TriangleAlert aria-hidden="true" />}एलर्जी · Allergies</h3>
          {/* Not recorded isn't the same as none. */}
          {allergies.length === 0 && (
            <p>
              <Bilingual>
                कोई एलर्जी लिखी नहीं है। हो तो डॉक्टर को बताएँ · None recorded. If you have one, tell the doctor.
              </Bilingual>
            </p>
          )}
          {allergies.map((a) => (
            <p key={a.id}><b>{a.title}</b>{a.details && ` · ${a.details}`}</p>
          ))}
        </div>
        <dl className="facts">
          <Fact icon={Droplet} label="ब्लड ग्रुप · Blood group">{profile.blood_group ?? NOT_RECORDED}</Fact>
          <Fact icon={Stethoscope} label="मेरे डॉक्टर · My doctor">
            {profile.doctor_name ?? NOT_RECORDED}
            {profile.doctor_phone && <PhoneLink phone={profile.doctor_phone} />}
          </Fact>
          {profile.hospital && <Fact icon={Hospital} label="अस्पताल · Hospital">{profile.hospital}</Fact>}
        </dl>
        {profile.care_notes && <Notice><p><b>ध्यान दें · Good to know:</b> {profile.care_notes}</p></Notice>}
      </Card>

      <div className="parent-columns">
        <Entries title="बीमारियाँ · Conditions" icon={Stethoscope} entries={ofKind("condition")} />
        <Card title={<Bilingual>अभी की दवाइयाँ · Medicines now</Bilingual>} icon={Pill}>
          {current.length === 0 && <p className="muted">कोई दवाई नहीं · None</p>}
          <ul className="rows">
            {current.map((m) => {
              const reason = entries.find((e) => e.id === m.condition_id);
              return (
                <li key={m.id} className="row">
                  <div>
                    <b>{medicineName(m)}</b>
                    <small>{[since(m.taking_since), reason?.title].filter(Boolean).join(" · ")}</small>
                  </div>
                </li>
              );
            })}
          </ul>
        </Card>
        <Entries title="ऑपरेशन · Operations" icon={Scissors} entries={ofKind("surgery")} />
        <Entries title="पुरानी दवाइयाँ · Past medicines" icon={Pill} entries={ofKind("past_medicine")} />
      </div>
      <p className="muted small">
        <Bilingual>
          यह आपके परिवार ने लिखा है। कुछ ग़लत हो तो उन्हें बताएँ · Your family wrote this. If something is wrong, tell them.
        </Bilingual>
      </p>
    </div>
  );
}

// One kind of entry as a card of its own; nothing when there are none.
function Entries({ title, icon, entries }: { title: string; icon: LucideIcon; entries: HistoryEntry[] }) {
  if (entries.length === 0) return null;
  return (
    <Card title={<Bilingual>{title}</Bilingual>} icon={icon}>
      <ul className="rows">
        {entries.map((e) => (
          <li key={e.id} className="row">
            <div>
              <b>{e.title}</b>
              <small>{[period(e), e.details].filter(Boolean).join(" · ")}</small>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
