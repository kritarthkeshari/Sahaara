import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { beep, soundOn, soundSupported, turnOnSound } from "../alarmSound";
import type { Alarm } from "../types";
import { ALERTS_CHANGED } from "./AlertsPanel";

// The SOS alarm for the earner and caregivers (SCOPE S12).
//
// It asks GET /me/alarms every 5 seconds. While an SOS is open it covers the
// screen with call buttons and whose app has shown it, and beeps every 2
// seconds until someone taps "I'm on it" or "False alarm"
// (POST /alerts/{id}/acknowledge). The alarm is decided by rules in the backend
// (keyword safety net or the help button), never by the AI. The same SOS is also
// in the chat (ChatPanel). It can ring only on a page that is open.
//
// Browsers block sound until the person clicks the page, so the header shows a
// "Turn on alarm sound" button until they do; any other click on the page turns
// the sound on too. That button also asks for desktop notifications, which
// still show when this tab is in the background.

export const POLL_MS = 5000;
const BEEP_MS = 2000;
const SOUND_BUTTON = "sound-off";

const ROLE_TEXT: Record<Alarm["contacts"][number]["role"], string> = {
  parent: "parent",
  owner: "earner",
  caregiver: "caregiver",
};

// "22:20" for an SOS from today, "19 Dec, 22:20" for an older one (India time).
export function whenText(iso: string, now: Date = new Date()): string {
  const zone = { timeZone: "Asia/Kolkata" } as const;
  const day = (d: Date) => d.toLocaleDateString("en-GB", { ...zone, day: "numeric", month: "short" });
  const at = new Date(iso);
  const time = at.toLocaleTimeString("en-GB", { ...zone, hour: "2-digit", minute: "2-digit" });
  return day(at) === day(now) ? time : `${day(at)}, ${time}`;
}

function deliveryText({ member_name, status, error }: Alarm["deliveries"][number]): string {
  if (status === "opened") return `✓ ${member_name}'s app has shown it`;
  if (status === "waiting") return `⚠ ${member_name} hasn't opened the app yet, please call`;
  if (status === "queued") return `Sending to ${member_name}…`;
  if (status === "sent") return `✓ Sent to ${member_name}`;
  return `⚠ Not delivered to ${member_name}${error ? ` (${error})` : ""}`;
}

export default function SosAlarm({ pollMs = POLL_MS }: { pollMs?: number }) {
  const [alarms, setAlarms] = useState<Alarm[]>([]);
  const [soundReady, setSoundReady] = useState(soundOn);
  const [error, setError] = useState<string | null>(null);
  const notified = useRef(new Set<string>());

  const load = useCallback(() => {
    api<Alarm[]>("/me/alarms")
      .then(setAlarms)
      .catch(() => {}); // a missed check is retried on the next tick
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

  // One desktop notification per SOS, if the person allowed them.
  useEffect(() => {
    if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
    for (const alarm of alarms) {
      if (notified.current.has(alarm.id)) continue;
      notified.current.add(alarm.id);
      new Notification(`SOS: ${alarm.parent_name} needs help`, {
        body: alarm.text, tag: alarm.id, requireInteraction: true,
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

  const soundButton = soundSupported() && !soundReady && (
    <button className={SOUND_BUTTON} onClick={turnOn}>🔕 Turn on alarm sound</button>
  );
  if (alarms.length === 0) return soundButton || null;

  const alarm = alarms[0];
  return (
    <>
      {soundButton}
      <div className="sos-overlay">
        <div className="sos-box" role="alertdialog" aria-modal="true"
             aria-labelledby="sos-title" aria-describedby="sos-what">
          <h2 id="sos-title">🚨 SOS: {alarm.parent_name} needs help</h2>
          <p id="sos-what" className="sos-what">
            {alarm.source === "web_button"
              ? "Pressed the help button in the app."
              : <>Said {alarm.source === "web_chat" ? "in the chat" : "in a message"}:{" "}
                  <q>{alarm.text}</q></>}
          </p>
          <p className="small">
            At {whenText(alarm.created_at)}
            {alarm.notify_count > 0 && ` · alert repeated ${alarm.notify_count} times`}
          </p>

          <h3>Call</h3>
          <ul className="call-list">
            {alarm.contacts.map((c) => (
              <li key={`${c.role}-${c.phone}`}>
                <a className="call" href={`tel:${c.phone}`}>
                  📞 {c.name} <span className="small">({ROLE_TEXT[c.role]}) {c.phone}</span>
                </a>
              </li>
            ))}
          </ul>

          {alarm.deliveries.length > 0 && (
            <ul className="small delivery-list">
              {alarm.deliveries.map((d, i) => <li key={i}>{deliveryText(d)}</li>)}
            </ul>
          )}

          <div className="sos-actions">
            <button className="primary big" autoFocus onClick={() => acknowledge(alarm.id, "on_it")}>
              I'm on it
            </button>
            <button className="big" onClick={() => acknowledge(alarm.id, "false_alarm")}>
              False alarm
            </button>
          </div>
          <p className="muted small">
            The rest of the family and {alarm.parent_name} are told who is handling it.
          </p>
          {soundSupported() && !soundReady && <p className="small">🔇 Tap anywhere to hear the alarm.</p>}
          {alarms.length > 1 && <p className="small">{alarms.length - 1} more SOS waiting after this one.</p>}
          {error && <p role="alert">{error}</p>}
        </div>
      </div>
    </>
  );
}
