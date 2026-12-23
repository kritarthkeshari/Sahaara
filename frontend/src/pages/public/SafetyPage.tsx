import { TriangleAlert } from "lucide-react";
import { usePageTitle } from "../../ui";
import CallToAction from "./CallToAction";
import { PROMISES } from "./copy";
import PointGrid from "./PointGrid";

// The same facts as "Safety" and "Known limits" in the README.
const CASES = [
  { when: "The AI misreads a prescription",
    then: "Nothing reaches your parent until you approve the list. Medicines it wasn't sure about are marked." },
  { when: "The AI isn't sure what a reply means",
    then: "No dose is marked. The message is sent to you to read." },
  { when: "The AI is down",
    then: "Emergency words are checked by rules first, so an SOS still goes out. A prescription can be typed in by hand." },
  { when: "Someone asks the chat for risky advice",
    then: "The chat can only read records, never change anything. Answers that name a dose not in the records are replaced." },
  { when: "A new medicine matches a recorded allergy",
    then: "It can't be approved until you confirm that you checked it with the doctor." },
  { when: "Someone looks for another family's records",
    then: "The app answers “not found”, so it doesn't even say that they exist." },
  { when: "Your parent changes their mind",
    then: "They turn reminders off with a button, or by typing STOP. Nothing more is sent." },
  { when: "Private details end up in a log line",
    then: "Phone numbers and email addresses are masked before the line is written." },
];

const LIMITS = [
  "Messages show only while the app is open. Nothing is pushed to a closed phone.",
  "This isn't medical advice, and no doctor has reviewed the home remedies.",
  "The allergy check knows a few drug families, not every medicine.",
  "The list of emergency words has gaps, so a message can be missed. In an emergency, call 112.",
  "It hasn't been tried by a real family yet. The demo family is made up.",
];

export default function SafetyPage() {
  usePageTitle("Safety");
  return (
    <>
      <section className="wrap section first">
        <header className="section-head">
          <h1>Careful <em>by design</em></h1>
          <p>The two worst mistakes are a wrong reminder and a missed call for help. Everything here is about those.</p>
        </header>
        <PointGrid points={PROMISES} />
      </section>

      <section className="wrap section">
        <header className="section-head">
          <h2>When something <em>goes wrong</em></h2>
          <p>What the app does then.</p>
        </header>
        <dl className="cases">
          {CASES.map((c) => <div key={c.when} className="card"><dt>{c.when}</dt><dd>{c.then}</dd></div>)}
        </dl>
      </section>

      <section className="wrap section">
        <div className="limits">
          <h2>What it <em>can&apos;t</em> do</h2>
          <ul>{LIMITS.map((l) => <li key={l}><TriangleAlert aria-hidden="true" />{l}</li>)}</ul>
        </div>
      </section>
      <CallToAction />
    </>
  );
}
