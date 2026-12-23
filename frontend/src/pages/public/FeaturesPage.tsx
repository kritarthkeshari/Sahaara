import { Check } from "lucide-react";
import type { ReactNode } from "react";
import { usePageTitle } from "../../ui";
import CallToAction from "./CallToAction";
import { ChatMock, ReviewMock, SheetMock, SosMock, StockMock } from "./Mocks";

type Feature = { title: string; text: string; points: string[]; mock: ReactNode };

const FEATURES: Feature[] = [
  {
    title: "One chat for everything",
    text: "Reminders arrive where your parent answers them, and alerts arrive where you do.",
    points: [
      "One tap for “I took it”, or a few typed words in Hindi, Hinglish or English",
      "Questions are answered only from your family's own records",
      "A reply the AI isn't sure about is sent to you instead of being guessed",
    ],
    mock: <ChatMock />,
  },
  {
    title: "An SOS that keeps ringing",
    text: "A call for help covers the screen of every family page that is open, with the numbers to call.",
    points: [
      "A big red button on every page of your parent's app, with time to cancel",
      "Emergency words typed in the chat raise it too, by rules and without the AI",
      "It rings until someone taps “I'm on it”, and everyone is told who that is",
    ],
    mock: <SosMock />,
  },
  {
    title: "Prescriptions and lab reports, read for you",
    text: "Take a photo. The AI turns it into a list, and you check it against the paper.",
    points: [
      "Anything the AI wasn't sure about is marked, so you know where to look",
      "New medicines are compared with recorded allergies and the ones taken now",
      "No reminder starts and no value is charted until you approve",
    ],
    mock: <ReviewMock />,
  },
  {
    title: "Ready for the doctor",
    text: "The medical history your family writes down becomes one page to print before a visit.",
    points: [
      "Allergies first, then conditions, medicines, missed doses and lab values",
      "What isn't recorded is said out loud, so a gap never reads as “none”",
      "Your parent can open their own history, in Hindi and English",
    ],
    mock: <SheetMock />,
  },
  {
    title: "Know before a strip runs out",
    text: "Record a refill once. Every dose marked taken counts it down.",
    points: [
      "Days left for each medicine, worked out from the real schedule",
      "A low-stock alert to you and the caregivers",
      "Whoever is at home can record a refill or correct the count",
    ],
    mock: <StockMock />,
  },
];

export default function FeaturesPage() {
  usePageTitle("Features");
  return (
    <>
      <section className="wrap section first">
        <header className="section-head">
          <h1>Everything about their medicines, <em>in one place</em></h1>
          <p>For you, for the person who helps at home, and for your parent.</p>
        </header>
        {FEATURES.map((f) => (
          <article key={f.title} className="feature">
            <div>
              <h2>{f.title}</h2>
              <p>{f.text}</p>
              <ul className="ticks">
                {f.points.map((p) => <li key={p}><span><Check aria-hidden="true" /></span>{p}</li>)}
              </ul>
            </div>
            <div className="feature-mock">{f.mock}</div>
          </article>
        ))}
      </section>
      <CallToAction />
    </>
  );
}
