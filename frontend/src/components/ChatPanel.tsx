import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import type { Alert, ChatLine, ChatReply } from "../types";
import { ALERTS_CHANGED } from "./AlertsPanel";
import { POLL_MS, whenText } from "./SosAlarm";

// The chat assistant (SCOPE S13) for the earner and the parent. It answers
// from the family's own records with read-only tools, so it can't change
// anything or send messages. The browser keeps the conversation (the server
// stores none of it) and sends the last MAX_HISTORY messages with each question.
//
// The earner's chat also lists every SOS from the last 24 hours, open or
// handled (SCOPE S12). An open SOS also covers the screen with the alarm.

export const MAX_QUESTION = 500; // characters; the API refuses longer questions
export const MAX_HISTORY = 10; // messages sent with each question, the new one included
const DAY_MS = 24 * 60 * 60 * 1000;

type Role = "earner" | "parent";

const TEXT: Record<Role, {
  title: string; note: string; placeholder: string; examples: string[];
  ask: string; busy: string; failed: string;
}> = {
  earner: {
    title: "Ask about the medicines",
    note: "Answers come only from your family's records. The assistant can't change anything "
      + "or send messages, and it doesn't give medical advice. In an emergency, call 112.",
    placeholder: "For example: what is due tonight?",
    examples: ["What is due tonight?", "Were any doses missed this week?",
      "Which medicines are running low?"],
    ask: "Ask",
    busy: "Looking it up…",
    failed: "Couldn't get an answer. Please try again.",
  },
  // Hindi first with English beside it, like the rest of the parent's screen.
  parent: {
    title: "दवाई के बारे में पूछें · Ask about your medicines",
    note: "जवाब आपके रिकॉर्ड से आते हैं। यह कुछ बदल नहीं सकता। तबीयत ख़राब हो तो लाल मदद बटन "
      + "दबाएँ या 112 पर कॉल करें। · Answers come from your records. It can't change "
      + "anything. If you feel unwell, press the red help button or call 112.",
    placeholder: "यहाँ लिखें · Type here",
    examples: ["आज रात कौन सी दवाई है?", "मेरी कौन सी दवाई ख़त्म होने वाली है?",
      "What do I take in the morning?"],
    ask: "पूछें · Ask",
    busy: "देख रहे हैं… · Looking it up…",
    failed: "जवाब नहीं मिला, फिर से पूछें · Couldn't get an answer. Please try again.",
  },
};

type Props = {
  role: Role;
  familyId: string;
  parentNames?: Record<string, string>; // earner: parent id -> name, for the SOS list
};

export default function ChatPanel({ role, familyId, parentNames = {} }: Props) {
  const text = TEXT[role];
  const [lines, setLines] = useState<ChatLine[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" }); // jsdom has no scrollIntoView
  }, [lines, busy]);

  async function send(question: string) {
    question = question.trim();
    if (!question || busy) return;
    const asked: ChatLine = { role: "user", text: question };
    const history = [...lines, asked];
    setLines(history);
    setDraft("");
    setError(null);
    setBusy(true);
    try {
      const reply = await api<ChatReply>("/chat", {
        json: {
          role,
          family_id: familyId,
          messages: history.slice(-MAX_HISTORY).map((l) => ({ role: l.role, text: l.text })),
        },
      });
      setLines([...history, { role: "assistant", text: reply.reply, kind: reply.kind }]);
    } catch (e) {
      // Take the question back off the screen and put it in the box, ready to ask again.
      setLines(lines);
      setDraft(question);
      setError(e instanceof ApiError && e.status === 429 ? e.detail : text.failed);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={`card chat-panel ${role}`}>
      <h3>{text.title}</h3>
      {role === "earner" && <RecentSos familyId={familyId} parentNames={parentNames} />}
      <p className="small muted">{text.note}</p>

      <div className="chat-log" role="log" aria-live="polite">
        {lines.map((l, i) => (
          <p key={i} className={`chat-line ${l.role} ${l.kind ?? ""}`}>{l.text}</p>
        ))}
        {busy && <p className="chat-line assistant muted">{text.busy}</p>}
        <div ref={endRef} />
      </div>

      {lines.length === 0 && (
        <div className="chat-examples">
          {text.examples.map((q) => (
            <button key={q} type="button" disabled={busy} onClick={() => send(q)}>{q}</button>
          ))}
        </div>
      )}
      {error && <p role="alert">{error}</p>}

      <form className="chat-form" onSubmit={(e) => { e.preventDefault(); send(draft); }}>
        <textarea
          aria-label={text.placeholder}
          placeholder={text.placeholder}
          value={draft}
          maxLength={MAX_QUESTION}
          rows={2}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) { // Enter asks; Shift+Enter is a new line
              e.preventDefault();
              send(draft);
            }
          }}
        />
        <button type="submit" disabled={busy || !draft.trim()}>{text.ask}</button>
      </form>
      {draft.length > MAX_QUESTION - 100 && (
        <p className="small muted">{draft.length}/{MAX_QUESTION}</p>
      )}
    </section>
  );
}

// Every SOS from the last 24 hours, newest first, reloaded every few seconds and
// whenever someone answers an alarm on this screen.
function RecentSos({ familyId, parentNames }: { familyId: string; parentNames: Record<string, string> }) {
  const [alerts, setAlerts] = useState<Alert[]>([]);

  useEffect(() => {
    const load = () => {
      api<Alert[]>(`/families/${familyId}/alerts?kind=sos`).then(setAlerts).catch(() => {});
    };
    load();
    const timer = setInterval(load, POLL_MS);
    window.addEventListener(ALERTS_CHANGED, load);
    return () => {
      clearInterval(timer);
      window.removeEventListener(ALERTS_CHANGED, load);
    };
  }, [familyId]);

  const recent = alerts.filter((a) => Date.now() - new Date(a.created_at).getTime() < DAY_MS);
  if (recent.length === 0) return null;
  return (
    <ul className="chat-sos" aria-label="SOS in the last 24 hours">
      {recent.map((a) => (
        <li key={a.id} className={a.status === "open" ? "open" : ""}>
          {a.status === "open" ? "🚨" : "✅"} SOS at {whenText(a.created_at)} ·{" "}
          {parentNames[a.parent_id] ?? "A parent"} {sosWhat(a)} · {sosState(a)}
        </li>
      ))}
    </ul>
  );
}

function sosWhat(a: Alert): string {
  if (a.details.source === "web_button") return "pressed the help button";
  const where = a.details.source === "web_chat" ? "in the chat" : "on Telegram";
  return `said ${where}: “${a.details.text ?? ""}”`;
}

function sosState(a: Alert): string {
  if (a.status === "open") return "no one has answered yet";
  return a.resolution === "false_alarm" ? "marked as a false alarm" : "someone is on it";
}
