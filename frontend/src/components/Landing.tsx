import { useRef, type ReactNode } from "react";
import { useScrollProgress } from "../motion";

// The signed-out page: a short story of what CareBridge does, then the sign-in.
// The first section is a 3D scene driven by scrolling: the section is tall, its
// stage sticks to the screen, and the CSS reads --p (0 to 1, set by
// useScrollProgress) to turn the phone, bring in the messages and change the copy.
// Every message shown is made up for the demo; no numbers are claimed.

const STEPS = [
  {
    title: "Reminders reach home",
    text: "At each dose time, your parent gets a message in the app's chat, in Hindi or English.",
  },
  {
    title: "Replies are understood",
    text: "They answer the way they talk: “le li”, “baad mein”. The AI reads it, and anything unclear is flagged for you.",
  },
  {
    title: "You know when it matters",
    text: "Missed doses and worrying replies reach you as alerts. Rules decide alerts, never the AI.",
  },
];

const FEATURES = [
  { icon: "💬", title: "One chat for everything", text: "Reminders, replies and alerts all arrive in the app's chat. One tap answers a reminder." },
  { icon: "🧠", title: "Replies in their words", text: "Free-text replies are read by the AI and shown to you with what it understood." },
  { icon: "🚨", title: "SOS that keeps ringing", text: "A help button and chest-pain words raise an alarm that repeats until someone answers." },
  { icon: "📄", title: "Prescriptions and lab reports", text: "Upload a photo; the AI reads it, and nothing is saved until you check and approve it." },
  { icon: "📈", title: "Trends at a glance", text: "Doses taken over time and lab values against the range each lab printed." },
  { icon: "💊", title: "Stock and days left", text: "See how many days of each medicine are left before it runs out." },
];

const PROMISES = [
  { title: "You approve what the AI reads", text: "Nothing extracted by the AI reaches your parent or the charts until the family owner approves it." },
  { title: "Rules raise alerts", text: "Alerts come from fixed rules, and a keyword safety net runs before the AI ever sees a message." },
  { title: "Private by default", text: "Phone numbers and names are masked in logs, and message text isn't stored with the AI calls." },
];

export default function Landing({ children }: { children: ReactNode }) {
  const scene = useRef<HTMLElement>(null);
  useScrollProgress(scene);

  return (
    <div className="landing">
      <section className="scrolly" ref={scene} aria-label="How CareBridge works">
        <div className="scrolly-stage">
          <div className="scrolly-copy">
            <p className="eyebrow">Medicine reminders for ageing parents</p>
            <h2 className="hero-title">
              Care that reaches home, <span className="gradient-text">on time.</span>
            </h2>
            <ol className="steps">
              {STEPS.map((s, i) => (
                <li key={s.title} className={`step step-${i + 1}`}>
                  <b>{s.title}</b>
                  <span>{s.text}</span>
                </li>
              ))}
            </ol>
            <a className="button primary glow" href="#start">Try the demo family</a>
          </div>

          <div className="scene" aria-hidden="true">
            <div className="capsule c1"><i /><i /></div>
            <div className="capsule c2"><i /><i /></div>
            <div className="capsule c3"><i /><i /></div>
            <div className="device">
              <div className="device-screen">
                <div className="device-head"><span className="dot" /> CareBridge bot</div>
                <p className="msg bot m1">🌅 सुप्रभात! सुबह की दवाई का समय।<br />Good morning! Time for your 8:00 medicines.</p>
                <p className="msg me m2">le li ✅</p>
                <p className="msg chip m3">Understood: taken</p>
                <p className="msg bot m4">🌙 Time for your 9:00 night medicines.</p>
                <p className="msg me m5">seene me dard hai</p>
              </div>
            </div>
            <div className="float-card f1"><b>✓ Taken</b><span>Morning dose, confirmed</span></div>
            <div className="float-card f2 danger"><b>🚨 SOS</b><span>Ringing until someone answers</span></div>
          </div>
        </div>
      </section>

      <section className="band">
        <p className="eyebrow reveal">Everything in one place</p>
        <h2 className="band-title reveal">Built for the child who lives far away</h2>
        <div className="feature-grid">
          {FEATURES.map((f) => (
            <article key={f.title} className="feature tilt reveal">
              <span className="feature-icon">{f.icon}</span>
              <h3>{f.title}</h3>
              <p>{f.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="band">
        <p className="eyebrow reveal">Careful by design</p>
        <h2 className="band-title reveal">The AI helps. You stay in charge.</h2>
        <div className="promise-row">
          {PROMISES.map((p, i) => (
            <article key={p.title} className="promise reveal">
              <span className="promise-num">0{i + 1}</span>
              <h3>{p.title}</h3>
              <p>{p.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="band start" id="start">
        {children}
      </section>
    </div>
  );
}
