import type { PrescriptionCheck } from "../types";

// The safety check on the review screen (SCOPE S17): recorded allergies, and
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

type Props = {
  check: PrescriptionCheck;
  choices: Record<string, boolean>; // the earner's own ticks, by medicine id
  onChoose: (id: string, stop: boolean) => void;
  confirmed: boolean;
  onConfirm: (confirmed: boolean) => void;
};

export default function SafetyCheck({ check, choices, onChoose, confirmed, onConfirm }: Props) {
  const text = (c: Current) => {
    if (c.status === "same") return "Also on the new prescription, unchanged.";
    if (c.status === "changed") return `Changed on the new prescription: ${c.changes.join("; ")}.`;
    return "Not on the new prescription. Did the doctor stop it? Ask if you aren't sure.";
  };

  return (
    <div className="card safety-check">
      <h3>Safety check</h3>

      <div className={`allergy-box${check.warnings.length ? " has" : ""}`}>
        {check.warnings.length > 0 ? (
          <div role="alert">
            <b>⚠️ Recorded allergy</b>
            {check.warnings.map((w) => <p key={w.medicine + w.allergy}>{w.reason}.</p>)}
            <label>
              <input type="checkbox" checked={confirmed} onChange={(e) => onConfirm(e.target.checked)} />{" "}
              I checked this with the doctor
            </label>
          </div>
        ) : (
          <b>{check.allergies.length
            ? `No match found with the recorded allergies (${check.allergies.join(", ")}).`
            : "No allergies are recorded, so none could be checked."}</b>
        )}
        <p className="small">
          This check knows only a few drug families and brand names, and doesn&apos;t compare related
          families. No match doesn&apos;t mean a medicine is safe: tell the doctor about every allergy.
        </p>
      </div>

      {check.current.length > 0 && (
        <>
          <h4>Taking now</h4>
          <p className="muted small">Tick the medicines to stop. Their reminders end when you approve.</p>
          <ul className="condition-list">
            {check.current.map((c) => {
              const name = `${c.name} ${c.strength ?? ""}`.trim();
              const stop = choices[c.id] ?? stopsByDefault(c);
              return (
                <li key={c.id}>
                  <label>
                    <input type="checkbox" checked={stop} onChange={(e) => onChoose(c.id, e.target.checked)} />{" "}
                    <b>Stop the old {name}</b>
                  </label>
                  <p className="small muted">{text(c)}</p>
                  {c.status !== "missing" && !stop && (
                    <p className="small warn-text">Both will send reminders, so a dose could be taken twice.</p>
                  )}
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}
