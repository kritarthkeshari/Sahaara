import {
  Bell, CalendarDays, Check, LayoutGrid, MessageCircle, Moon, Phone, Pill, Plus, ScanText,
  Siren, Sun, Sunrise, TriangleAlert, Users, type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Avatar, Badge, LogoMark, type Tone } from "../../ui";

// Small drawings of the app for the public pages, made of the app's own parts. They are
// decoration: hidden from screen readers, and nothing in them can be pressed. The people,
// messages and medicines are made up.

function Mock({ className, children }: { className: string; children: ReactNode }) {
  return <div className={`mock ${className}`} aria-hidden="true">{children}</div>;
}

const TABS: { icon: LucideIcon; text: string }[] = [
  { icon: LayoutGrid, text: "Today" }, { icon: Pill, text: "Medicines" },
  { icon: ScanText, text: "Lab results" }, { icon: Users, text: "People" },
];

const BOARD: { icon: LucideIcon; title: string; doses: { time: string; name: string; tone: Tone; status: string }[] }[] = [
  { icon: Sunrise, title: "Morning", doses: [
    { time: "08:00", name: "Blood pressure tablet", tone: "ok", status: "Taken" },
    { time: "08:00", name: "Diabetes tablet", tone: "ok", status: "Taken" },
  ] },
  { icon: Sun, title: "Afternoon", doses: [
    { time: "14:00", name: "Calcium tablet", tone: "info", status: "Waiting for a reply" },
  ] },
  { icon: Moon, title: "Night", doses: [
    { time: "21:00", name: "Diabetes tablet", tone: "neutral", status: "Upcoming" },
    { time: "21:00", name: "Cholesterol tablet", tone: "neutral", status: "Upcoming" },
  ] },
];

// The family's page of one parent, in the hero.
export function DashboardMock() {
  return (
    <Mock className="mock-app">
      <div className="mock-bar">
        <span className="logo"><LogoMark />CareBridge</span>
        <span className="mock-round"><Bell /><i /></span>
        <span className="date"><CalendarDays />Today</span>
        <Avatar name="Asha Verma" size="sm" />
      </div>
      <div className="tabs">
        {TABS.map(({ icon: Icon, text }, i) => (
          <span key={text} className={i === 0 ? "active" : undefined}><Icon />{text}</span>
        ))}
      </div>
      <div className="board">
        {BOARD.map(({ icon: Icon, title, doses }) => (
          <div key={title} className="column">
            <b className="column-title"><Icon />{title}</b>
            {doses.map((d) => (
              <div key={d.name} className="dose-card">
                <time>{d.time}</time><b>{d.name}</b><Badge tone={d.tone}>{d.status}</Badge>
              </div>
            ))}
          </div>
        ))}
      </div>
    </Mock>
  );
}

export function ChatMock() {
  return (
    <Mock className="mock-card">
      <p className="mock-title"><MessageCircle />आपके संदेश · Your messages</p>
      <div className="bubble bot">
        सुबह की दवाई का समय हो गया है। Time for your morning medicines.
        <span className="bubble-actions">
          <span className="btn btn-primary btn-sm">ले ली</span>
          <span className="btn btn-secondary btn-sm">अभी नहीं</span>
        </span>
      </div>
      <div className="bubble me">le li<span className="meta">Understood as: taken</span></div>
      <div className="bubble bot">बहुत अच्छे! Well done.</div>
    </Mock>
  );
}

export function SosMock() {
  return (
    <Mock className="mock-card mock-sos">
      <span className="sos-icon"><Siren /></span>
      <b className="mock-heading">SOS: Papa needs help</b>
      <p className="muted small">Pressed the help button in the app.</p>
      <span className="btn btn-secondary btn-lg"><Phone />Call Papa</span>
      <span className="btn btn-danger btn-lg">I&apos;m on it</span>
    </Mock>
  );
}

export function ReviewMock() {
  return (
    <Mock className="mock-card">
      <p className="mock-title"><ScanText />Check the prescription</p>
      {[["Blood pressure tablet", "Morning", false], ["Acidity capsule", "Before breakfast?", true]].map(
        ([name, when, flagged]) => (
          <div key={String(name)} className="review-row" data-flagged={flagged}>
            <header>
              <b>{name}</b>
              {flagged && <Badge tone="warn" icon={TriangleAlert}>Check this one</Badge>}
            </header>
            <p className="muted small">{when}</p>
          </div>
        ))}
      <span className="btn btn-secondary btn-md"><Plus />Add medicine</span>
      <span className="btn btn-primary btn-md"><Check />Approve and start reminders</span>
    </Mock>
  );
}

export function SheetMock() {
  return (
    <Mock className="mock-card mock-sheet">
      <b className="mock-heading">Papa</b>
      <p className="muted small">Doctor visit sheet</p>
      <div className="allergies has"><p><TriangleAlert /><b>Allergies:</b> penicillin</p></div>
      {["Conditions", "Taking now", "Questions for the doctor"].map((title) => (
        <div key={title}><b>{title}</b><i /><i /></div>
      ))}
    </Mock>
  );
}

export function StockMock() {
  return (
    <Mock className="mock-card">
      <p className="mock-title"><Pill />Medicine stock</p>
      {[["Blood pressure tablet", "72%", false], ["Diabetes tablet", "12%", true]].map(([name, width, low]) => (
        <div key={String(name)} className="tile stock">
          <header><b>{name}</b>{low && <Badge tone="warn" icon={TriangleAlert}>Low</Badge>}</header>
          <div className="meter"><div className={low ? "meter-fill low" : "meter-fill"} style={{ width: String(width) }} /></div>
        </div>
      ))}
    </Mock>
  );
}
