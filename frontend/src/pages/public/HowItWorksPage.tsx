import { Check, HandHeart, HeartPulse, UserRound, type LucideIcon } from "lucide-react";
import { usePageTitle } from "../../ui";
import CallToAction from "./CallToAction";

const STEPS = [
  { title: "Set up your family",
    text: "You add your parent by phone number and invite whoever helps at home. You are the earner: the one who approves things." },
  { title: "Your parent says yes",
    text: "Their own screen asks first, in Hindi and English. Nothing is sent before they agree, and they can stop it at any time." },
  { title: "Upload a prescription",
    text: "The AI reads the photo into a list. You correct it, look at the safety check and approve it. Only then do reminders start." },
  { title: "Reminders go out",
    text: "At each dose time a message arrives with two buttons. If nobody answers, one more follows an hour later." },
  { title: "You hear about what matters",
    text: "Still no answer? You get a missed-dose alert. A call for help rings on every open page of your family." },
];

const ROLES: { icon: LucideIcon; name: string; who: string; can: string[] }[] = [
  { icon: UserRound, name: "The earner", who: "You, living far away", can: [
    "Approves what the AI reads", "Writes the medical history", "Asks the chat about medicines", "Answers alerts",
  ] },
  { icon: HandHeart, name: "The caregiver", who: "Someone near your parent", can: [
    "Marks doses given", "Records refills", "Uploads prescriptions and reports", "Answers alerts",
  ] },
  { icon: HeartPulse, name: "The parent", who: "Big buttons, Hindi first", can: [
    "Answers reminders with one tap", "Asks about their own medicines", "Opens their medical history", "Presses the help button",
  ] },
];

export default function HowItWorksPage() {
  usePageTitle("How it works");
  return (
    <>
      <section className="wrap section first">
        <header className="section-head">
          <h1>From a photo of a prescription <em>to a dose taken</em></h1>
          <p>Five steps. The AI reads, people decide, and fixed rules raise the alerts.</p>
        </header>
        <ol className="walkthrough">
          {STEPS.map((s) => <li key={s.title}><div className="card"><h2>{s.title}</h2><p>{s.text}</p></div></li>)}
        </ol>
      </section>

      <section className="wrap section">
        <header className="section-head">
          <h2>Three logins, <em>one family</em></h2>
          <p>Each person sees what they need. One phone number can have more than one role.</p>
        </header>
        <ul className="points three">
          {ROLES.map(({ icon: Icon, name, who, can }) => (
            <li key={name} className="card">
              <span className="icon-tile"><Icon aria-hidden="true" /></span>
              <h3>{name}</h3>
              <p>{who}</p>
              <ul className="ticks">
                {can.map((c) => <li key={c}><span><Check aria-hidden="true" /></span>{c}</li>)}
              </ul>
            </li>
          ))}
        </ul>
      </section>
      <CallToAction />
    </>
  );
}
