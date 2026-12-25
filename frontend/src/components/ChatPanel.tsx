import { MessageCircle, Send } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { chime, turnOnSound } from "../alarmSound";
import { ALERTS_CHANGED, POLL_MS } from "../alerts";
import { api, ApiError } from "../api";
import type { ChatMessage, ChatReply, RoleName } from "../types";
import { Bilingual, Button, Card, ErrorNote } from "../ui";
import ChatBubble, { type Line, type Resolution } from "./ChatBubble";

// The chat (SCOPE S19), where the bot and the family talk:
//
//   parent     reminders to answer with a button or in their own words, and questions
//   earner     alerts about the parents to answer, and questions (the assistant, S13)
//   caregiver  alerts to answer; they can't type
//
// The bot's messages are kept by the server and checked every few seconds. What people
// type and the assistant's answers are only in this browser: the server stores none of
// it, and the last MAX_HISTORY of those lines go with each new question.

export const MAX_QUESTION = 500; // characters; the API refuses longer messages
export const MAX_HISTORY = 10; // lines sent with each question, the new one included

const FAMILY_TEXT = {
  title: "CareBridge bot",
  note: "Alerts about your parents come here. You can also ask about their medicines: "
    + "answers come only from your family's records and aren't medical advice. "
    + "In an emergency, call 112.",
  placeholder: "For example: what is due tonight?",
  examples: ["What is due tonight?", "Were any doses missed this week?",
    "Which medicines are running low?"],
  ask: "Ask",
  busy: "Looking it up…",
  failed: "That didn't work. Please try again.",
  empty: "No messages yet.",
  loading: "Loading…",
};

const TEXT: Record<RoleName, typeof FAMILY_TEXT> = {
  earner: FAMILY_TEXT,
  caregiver: {
    ...FAMILY_TEXT,
    note: "Alerts about the parents come here. In an emergency, call 112.",
  },
  // Hindi first with English beside it, like the rest of the parent's screen.
  parent: {
    title: "आपके संदेश · Your messages",
    note: "दवाई का संदेश यहीं आएगा। बटन दबाएँ, या लिखकर जवाब दें या कुछ पूछें। तबीयत ख़राब हो "
      + "तो लाल मदद बटन दबाएँ या 112 पर कॉल करें। · Reminders come here. Tap a button, or type "
      + "to answer or ask. If you feel unwell, press the red help button or call 112.",
    placeholder: "यहाँ लिखें · Type here",
    examples: ["आज रात कौन सी दवाई है?", "मेरी कौन सी दवाई ख़त्म होने वाली है?",
      "What do I take in the morning?"],
    ask: "भेजें · Send",
    busy: "देख रहे हैं… · Looking it up…",
    failed: "नहीं भेजा जा सका, फिर से कोशिश करें · Couldn't send it. Please try again.",
    empty: "अभी कोई संदेश नहीं · No messages yet.",
    loading: "खुल रहा है… · Loading…",
  },
};

// The parent's note while they haven't said yes to messages, or said STOP: they can read
// what is already here, but there's no box to type in.
const REMINDERS_OFF = "रिमाइंडर अभी बंद हैं। ये आपके पुराने संदेश हैं। तबीयत ख़राब हो तो लाल मदद बटन "
  + "दबाएँ या 112 पर कॉल करें। · Reminders are off. These are your earlier messages. If you "
  + "feel unwell, press the red help button or call 112.";

type Props = {
  role: RoleName;
  familyId: string;
  canType: boolean; // a caregiver, or a parent who hasn't said yes to messages, can't
  onChanged?: () => void; // an answer here changed the doses or the consent
  pollMs?: number;
};

export default function ChatPanel({ role, familyId, canType, onChanged, pollMs = POLL_MS }: Props) {
  const text = TEXT[role];
  const [lines, setLines] = useState<Line[] | null>(null); // null: not loaded yet
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const known = useRef<Set<string> | null>(null); // the server's lines already here
  const log = useRef<HTMLDivElement>(null);

  const show = useCallback((messages: ChatMessage[]) => {
    known.current = new Set(messages.map((m) => m.id));
    setLines((shown) => merge(shown ?? [], messages));
  }, []);

  // Check for new messages every few seconds, when an alert was answered elsewhere on the
  // page, and when a parent says yes to messages (canType). While something is being sent
  // this stops, and a check still on its way is ignored: it's older than the answer to
  // what was just sent.
  useEffect(() => {
    if (busy) return;
    let current = true;
    const check = () => {
      api<ChatMessage[]>(`/chat/messages?role=${role}&family_id=${familyId}`)
        .then((messages) => {
          if (!current) return;
          const before = known.current;
          if (before && messages.some((m) => m.sender === "bot" && !before.has(m.id))) chime();
          show(messages);
        })
        .catch(() => {}); // a missed check is retried on the next tick
    };
    check();
    const timer = setInterval(check, pollMs);
    window.addEventListener(ALERTS_CHANGED, check);
    return () => {
      current = false;
      clearInterval(timer);
      window.removeEventListener(ALERTS_CHANGED, check);
    };
  }, [busy, canType, role, familyId, pollMs, show]);

  // Browsers allow sound only after a click or key press on the page (see alarmSound.ts).
  useEffect(() => {
    window.addEventListener("pointerdown", turnOnSound);
    window.addEventListener("keydown", turnOnSound);
    return () => {
      window.removeEventListener("pointerdown", turnOnSound);
      window.removeEventListener("keydown", turnOnSound);
    };
  }, []);

  // Keep the newest line in view. This scrolls the chat only, never the page.
  const count = lines?.length;
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [count, busy]);

  // Run one thing that talks to the server. Returns the error, if there was one.
  async function run(action: () => Promise<void>): Promise<unknown> {
    setError(null);
    setBusy(true);
    try {
      await action();
      return null;
    } catch (e) {
      setError(e instanceof ApiError && e.refused ? e.detail : text.failed);
      return e;
    } finally {
      setBusy(false);
    }
  }

  // A button under a reminder: "I took it" or "Not yet".
  const tap = (data: string) => run(async () => {
    show(await api<ChatMessage[]>("/chat/tap", { json: { role, family_id: familyId, data } }));
    onChanged?.();
  });

  // "I've seen it" under an alert. The event reloads the other places that show alerts.
  const seen = (alertId: string, resolution?: Resolution) => run(async () => {
    await api(`/alerts/${alertId}/acknowledge`,
              resolution ? { json: { resolution } } : { method: "POST" });
    window.dispatchEvent(new Event(ALERTS_CHANGED));
  });

  async function send(words: string) {
    words = words.trim();
    if (!words || busy) return;
    const typed: Line = { role: "user", text: words };
    // Only the talk with the assistant goes along, not the replies to the bot.
    const history = [...(lines ?? []).filter((l) => l.role && !l.message), typed]
      .slice(-MAX_HISTORY).map((l) => ({ role: l.role, text: l.text }));
    setLines((shown) => [...(shown ?? []), typed]);
    setDraft("");
    const failed = await run(async () => {
      const reply = await api<ChatReply>("/chat", {
        json: { role, family_id: familyId, messages: history },
        seconds: 90, // the assistant looks things up and may need a few steps
      });
      setLines((shown) => settle(shown ?? [], typed, reply));
      show(reply.messages);
      if (reply.message_id) onChanged?.();
    });
    if (failed) { // take it off the screen and put it back in the box, ready to send again
      setLines((shown) => (shown ?? []).filter((l) => l !== typed));
      setDraft(words);
    }
  }

  // Before a parent has said yes, there's a chat only if something is in it, such as who
  // answered their call for help.
  if (role === "parent" && !canType && !lines?.length) return null;
  const last = lines?.at(-1);
  const answering = busy && last?.role === "user" && !last.message; // typed, no answer yet
  return (
    <Card title={<Bilingual>{text.title}</Bilingual>} icon={MessageCircle} className="chat"
          hint={<Bilingual>{role === "parent" && !canType ? REMINDERS_OFF : text.note}</Bilingual>}>
      <div className="chat-log" role="log" aria-live="polite" ref={log}>
        {!lines?.length && <p className="muted">{lines ? text.empty : text.loading}</p>}
        {/* Lines are only ever added at the end, so the index is a stable key. */}
        {lines?.map((line, i) => (
          <ChatBubble key={i} line={line} busy={busy} onTap={tap} onSeen={seen} />
        ))}
        {answering && <p className="bubble bot muted">{text.busy}</p>}
      </div>
      <ErrorNote>{error}</ErrorNote>

      {canType && (
        <>
          {lines && !lines.some((l) => l.role) && (
            <div className="chips">
              {text.examples.map((q) => (
                <button key={q} type="button" className="chip" disabled={busy} onClick={() => send(q)}>{q}</button>
              ))}
            </div>
          )}
          <form className="composer" onSubmit={(e) => { e.preventDefault(); send(draft); }}>
            <textarea
              aria-label={text.placeholder}
              placeholder={text.placeholder}
              value={draft}
              maxLength={MAX_QUESTION}
              rows={1}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) { // Enter sends; Shift+Enter is a new line
                  e.preventDefault();
                  send(draft);
                }
              }}
            />
            <Button type="submit" variant="primary" icon={Send} disabled={busy || !draft.trim()}>{text.ask}</Button>
          </form>
          {draft.length > MAX_QUESTION - 100 && (
            <p className="muted small">{draft.length}/{MAX_QUESTION}</p>
          )}
        </>
      )}
    </Card>
  );
}

// Put the server's latest messages into what's on the screen: lines that are already
// there are updated in place, new ones go at the end.
export function merge(shown: Line[], messages: ChatMessage[]): Line[] {
  const latest = new Map(messages.map((m) => [m.id, m]));
  const there = new Set(shown.map((l) => l.message?.id));
  return [
    ...shown.map((l) => (l.message ? { ...l, message: latest.get(l.message.id) ?? l.message } : l)),
    ...messages.filter((m) => !there.has(m.id)).map((message) => ({ message })),
  ];
}

// The server has handled what was typed. A reply to the bot becomes the server's line for
// it, with the typed words kept; a question gets the assistant's answer under it.
function settle(shown: Line[], typed: Line, reply: ChatReply): Line[] {
  const message = reply.messages.find((m) => m.id === reply.message_id);
  if (message) return shown.map((l) => (l === typed ? { ...l, message } : l));
  return [...shown, { role: "assistant", text: reply.reply ?? "", kind: reply.kind }];
}
