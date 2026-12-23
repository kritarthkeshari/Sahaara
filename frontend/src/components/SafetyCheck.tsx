import { ShieldCheck, TriangleAlert } from "lucide-react";
import type { PrescriptionCheck } from "../types";
import { Card, Notice } from "../ui";

// The safety check on the review page (SCOPE S17): recorded allergies, and
// each medicine the parent takes now next to the new prescription. The API
// works it out with plain rules; the earner decides what to stop.

type Current = PrescriptionCheck["current"][number];

// Ticked to start with only when the new prescription has the same medicine:
// keeping both would remind twice. A medicine that's merely missing is a
// question for the earner, so it's never ticked for them.
export function stopsByDefault(c: Current): boolean {
  return c.status !== "missing";
}

export function stopIds(check: PrescriptionCheck, choices: Record<string, boolean>): string[] {
  return check.current.filter((c) => choices[c.id] ?? stopsByDefault(c)).map((c) => c.id);
}

function explain(c: Current): string {
  if (c.status === "same") return "Also on the new prescription, unchanged.";
  if (c.status === "changed") return `Changed on the new prescription: ${c.changes.join("; ")}.`;
  return "Not on the new prescription. Did the doctor stop it? Ask if you aren't sure.";
}

type Props = {
  check: PrescriptionCheck;
  choices: Record<string, boolean>; // the earner's own ticks, by medicine id
  onChoose: (id: string, stop: boolean) => void;
  confirmed: boolean;
  onConfirm: (confirmed: boolean) => void;
};

export default function SafetyCheck({ check, choices, onChoose, confirmed, onConfirm }: Props) {
  return (
    <Card title="Safety check" hint="Recorded allergies, and what your parent takes now." icon={ShieldCheck}>
      {check.warnings.length > 0 ? (
        <Notice tone="bad" role="alert">
          <b>Recorded allergy</b>
          {check.warnings.map((w) => <p key={w.medicine + w.allergy}>{w.reason}.</p>)}
          <label className="check">
            <input type="checkbox" checked={confirmed} onChange={(e) => onConfirm(e.target.checked)} />
            I checked this with the doctor
          </label>
        </Notice>
      ) : (
        <Notice>
          <b>{check.allergies.length
            ? `No match found with the recorded allergies (${check.allergies.join(", ")}).`
            : "No allergies are recorded, so none could be checked."}</b>
        </Notice>
      )}
      <p className="muted small">
        This check knows only a few drug families and brand names, and doesn&apos;t compare related
        families. No match doesn&apos;t mean a medicine is safe: tell the doctor about every allergy.
      </p>

      {check.current.length > 0 && (
        <>
          <h3>Taking now</h3>
          <p className="muted small">Tick the medicines to stop. Their reminders end when you approve.</p>
          <ul className="rows">
            {check.current.map((c) => {
              const stop = choices[c.id] ?? stopsByDefault(c);
              return (
                <li key={c.id} className="row">
                  <div>
                    <label className="check">
                      <input type="checkbox" checked={stop} onChange={(e) => onChoose(c.id, e.target.checked)} />
                      Stop the old {`${c.name} ${c.strength ?? ""}`.trim()}
                    </label>
                    <p className="muted small">{explain(c)}</p>
                    {c.status !== "missing" && !stop && (
                      <p className="warn-text small">
                        <TriangleAlert aria-hidden="true" />
                        Both will send reminders, so a dose could be taken twice.
                      </p>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </Card>
  );
}
