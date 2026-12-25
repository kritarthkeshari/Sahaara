import { BellOff, CircleAlert, CircleCheck, Phone, Siren, WifiOff } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { beep, soundOn, soundSupported, turnOnSound } from "../alarmSound";
import { ALERTS_CHANGED, POLL_MS } from "../alerts";
import { api, ApiError } from "../api";
import { whenText } from "../time";
import type { Alarm, SosCall } from "../types";
import { Badge, Button, ErrorNote } from "../ui";

// The SOS alarm for the earner and caregivers (SCOPE S12).
//
// It asks GET /me/alarms every 5 seconds. While an SOS is open it covers the
// screen with call buttons and whose app has shown it, and beeps every 2
// seconds until someone taps "I'm on it" or "False alarm"
// (POST /alerts/{id}/acknowledge). The alarm is decided by rules in the backend
// (keyword safety net or the help button), never by the AI. The same SOS is also
// in the chat (ChatPanel). It can ring only on a page that is open.
//
// If a few checks in a row get no answer, the top bar says that no SOS can ring here for now.
//
// Browsers block sound until the person clicks the page, so the top bar shows a
// "Turn on alarm sound" button until they do; any other click on the page turns
// the sound on too. That button also asks for desktop notifications, which
// still show when this tab is in the background.

const BEEP_MS = 2000;
const MISSED_LIMIT = 3; // one missed check happens; three in a row is a lost connection
const SOUND_BUTTON = "sound-off";

const ROLE_TEXT: Record<Alarm["contacts"][number]["role"], string> = {
  parent: "parent",
  owner: "earner",
  caregiver: "caregiver",
};

// How the parent asked for help.
const howTheyAsked = ({ source, text }: Pick<SosCall, "source" | "text">) => (source === "web_button"
  ? "Pressed the help button in the app."
  : <>Said {source === "web_chat" ? "in the chat" : "in a message"}: <q>{text}</q></>);

// While the alarm is open, asking again doesn't start another one. The last few times are
// shown, so the call buttons stay on the screen.
const SHOWN_AGAIN = 3;

// How far the alert got with each member of the family.
function deliveryText({ member_name, status, error }: Alarm["deliveries"][number]) {
  if (status === "opened") return { ok: true, text: `${member_name}'s app has shown it` };
  if (status === "waiting") return { ok: false, text: `${member_name} hasn't opened the app yet, please call` };
  if (status === "queued") return { ok: true, text: `Sending to ${member_name}…` };
  if (status === "sent") return { ok: true, text: `Sent to ${member_name}` };
  return { ok: false, text: `Not delivered to ${member_name}${error ? ` (${error})` : ""}` };
}

export default function SosAlarm({ pollMs = POLL_MS }: { pollMs?: number }) {
  const [alarms, setAlarms] = useState<Alarm[]>([]);
  const [missed, setMissed] = useState(0); // checks in a row without an answer
  const [soundReady, setSoundReady] = useState(soundOn);
  const [error, setError] = useState<string | null>(null);
  const notified = useRef(new Set<string>());

  const load = useCallback(() => {
    api<Alarm[]>("/me/alarms")
      .then((open) => { setAlarms(open); setMissed(0); })
      .catch(() => setMissed((n) => n + 1)); // tried again on the next tick
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, pollMs);
    return () => clearInterval(timer);
  }, [load, pollMs]);

  // Any click or key press on the page turns the sound on. The sound button
  // handles its own click (it also asks for notifications).
  useEffect(() => {
    if (soundReady || !soundSupported()) return;
    const unlock = (event: Event) => {
      if (event.target instanceof Element && event.target.closest(`.${SOUND_BUTTON}`)) return;
      setSoundReady(turnOnSound());
    };
    window.addEventListener("pointerdown", unlock);
    window.addEventListener("keydown", unlock);
    return () => {
      window.removeEventListener("pointerdown", unlock);
      window.removeEventListener("keydown", unlock);
    };
  }, [soundReady]);

  // Beep while any SOS is open.
  const ringing = alarms.length > 0;
  useEffect(() => {
    if (!ringing || !soundReady) return;
    beep();
    const timer = setInterval(beep, BEEP_MS);
    return () => clearInterval(timer);
  }, [ringing, soundReady]);

  // One desktop notification each time they ask for help, if the person allowed them.
  useEffect(() => {
    if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
    for (const alarm of alarms) {
      const last = alarm.again.at(-1) ?? alarm;
      const call = `${alarm.id} ${alarm.again.length}`;
      if (notified.current.has(call)) continue;
      notified.current.add(call);
      new Notification(`SOS: ${alarm.parent_name} needs help`, {
        body: last.text, tag: call, requireInteraction: true,
      });
    }
  }, [alarms]);

  function turnOn() {
    setSoundReady(turnOnSound());
    beep(); // one test beep, so they hear that it works
    if (typeof Notification !== "undefined" && Notification.permission === "default") {
      void Notification.requestPermission();
    }
  }

  async function acknowledge(id: string, resolution: "on_it" | "false_alarm") {
    setError(null);
    try {
      await api(`/alerts/${id}/acknowledge`, { json: { resolution } });
      setAlarms((open) => open.filter((a) => a.id !== id));
      load();
      window.dispatchEvent(new Event(ALERTS_CHANGED)); // the alerts list reloads too
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save. Try again.");
    }
  }

  const silent = soundSupported() && !soundReady;
  return (
    <>
      {missed >= MISSED_LIMIT && (
        <span role="alert"><Badge tone="bad" icon={WifiOff}>No connection: an SOS can&apos;t ring here</Badge></span>
      )}
      {silent && <Button className={SOUND_BUTTON} icon={BellOff} onClick={turnOn}>Turn on alarm sound</Button>}
      {/* Drawn straight into the body, so no page or menu can sit on top of it. */}
      {ringing && createPortal(
        <AlarmBox alarm={alarms[0]} others={alarms.length - 1} silent={silent} error={error}
                  onAnswer={(resolution) => acknowledge(alarms[0].id, resolution)} />,
        document.body,
      )}
    </>
  );
}

type BoxProps = {
  alarm: Alarm;
  others: number; // more SOS calls waiting behind this one
  silent: boolean; // the browser doesn't allow sound yet
  error: string | null;
  onAnswer: (resolution: "on_it" | "false_alarm") => void;
};

function AlarmBox({ alarm, others, silent, error, onAnswer }: BoxProps) {
  return (
    <div className="sos-overlay">
      <div className="sos-box" role="alertdialog" aria-modal="true"
           aria-labelledby="sos-title" aria-describedby="sos-what">
        <header>
          <span className="sos-icon"><Siren aria-hidden="true" /></span>
          <h2 id="sos-title">SOS: {alarm.parent_name} needs help</h2>
          <p id="sos-what">{howTheyAsked(alarm)}</p>
          <p className="muted small">
            At {whenText(alarm.created_at)}
            {alarm.notify_count > 0 && ` · alert repeated ${alarm.notify_count} times`}
          </p>
          {alarm.again.slice(-SHOWN_AGAIN).map((call) => (
            <p key={call.at}><b>Asked again at {whenText(call.at)}:</b> {howTheyAsked(call)}</p>
          ))}
        </header>

        <h3>Call</h3>
        <ul className="call-list">
          {alarm.contacts.map((c) => (
            <li key={`${c.role}-${c.phone}`}>
              <a className="btn btn-secondary btn-lg" href={`tel:${c.phone}`}>
                <Phone aria-hidden="true" />
                {c.name} <small>({ROLE_TEXT[c.role]}) {c.phone}</small>
              </a>
            </li>
          ))}
        </ul>

        {alarm.deliveries.length > 0 && (
          <ul className="deliveries">
            {alarm.deliveries.map((d, i) => {
              const { ok, text } = deliveryText(d);
              const Icon = ok ? CircleCheck : CircleAlert;
              return <li key={i} className={ok ? "ok" : "warn"}><Icon aria-hidden="true" />{text}</li>;
            })}
          </ul>
        )}

        <div className="sos-actions">
          <Button variant="danger" size="lg" autoFocus onClick={() => onAnswer("on_it")}>I&apos;m on it</Button>
          <Button size="lg" onClick={() => onAnswer("false_alarm")}>False alarm</Button>
        </div>
        <ErrorNote>{error}</ErrorNote>
        <p className="muted small">
          The rest of the family and {alarm.parent_name} are told who is handling it.
          {silent && " Tap anywhere to hear the alarm."}
          {others > 0 && ` ${others} more SOS waiting after this one.`}
        </p>
      </div>
    </div>
  );
}
