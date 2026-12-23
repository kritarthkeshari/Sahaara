import { ButtonLink, usePageTitle } from "../../ui";
import CallToAction from "./CallToAction";
import { FEATURES, PROMISES } from "./copy";
import { DashboardMock } from "./Mocks";
import PointGrid from "./PointGrid";

const STEPS = [
  { title: "Reminders reach home",
    text: "At each dose time, your parent gets a message in the app's chat, in Hindi or English." },
  { title: "Replies are understood",
    text: "They answer the way they talk: “le li”, “baad mein”. The AI reads it, and anything unclear is sent to you." },
  { title: "You know when it matters",
    text: "Missed doses and worrying replies reach you as alerts. Fixed rules decide them, never the AI." },
];

export default function HomePage() {
  usePageTitle("Medicine reminders for ageing parents");
  return (
    <>
      <section className="hero">
        <div className="wrap">
          <h1>Care that reaches home, <em>on time.</em></h1>
          <p>
            Medicine reminders for parents who live far away, and alerts for you when a dose is
            missed or something is wrong.
          </p>
          <div className="actions center">
            <ButtonLink to="/signin" variant="primary" size="lg">Try the demo family</ButtonLink>
            <ButtonLink to="/how-it-works" size="lg">See how it works</ButtonLink>
          </div>
        </div>
        <div className="wrap hero-mock"><DashboardMock /></div>
      </section>

      <section className="wrap section">
        <header className="section-head">
          <h2>From a reminder to <em>peace of mind</em></h2>
          <p>Your parent answers in the way that suits them. You only hear about what needs you.</p>
        </header>
        <ol className="steps">
          {STEPS.map((s) => <li key={s.title} className="card"><h3>{s.title}</h3><p>{s.text}</p></li>)}
        </ol>
      </section>

      <section className="wrap section">
        <header className="section-head">
          <h2>Built for the child who <em>lives far away</em></h2>
          <p>Everything about your parent&apos;s medicines in one place.</p>
        </header>
        <PointGrid points={FEATURES} />
        <div className="actions center"><ButtonLink to="/features">See every feature</ButtonLink></div>
      </section>

      <section className="wrap section">
        <header className="section-head">
          <h2>The AI helps. <em>You stay in charge.</em></h2>
          <p>A wrong reminder can hurt someone, so a person or a fixed rule has the last word.</p>
        </header>
        <PointGrid points={PROMISES} />
        <div className="actions center"><ButtonLink to="/safety">What happens when something goes wrong</ButtonLink></div>
      </section>

      <CallToAction />
    </>
  );
}
