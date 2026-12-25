import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { whenText } from "../time";
import type { MessageLogItem } from "../types";
import { ErrorNote, Loading } from "../ui";

// The parent's conversation with the bot, like a chat: our messages on the
// left (as the parent saw them), their replies on the right. Reply text is
// never stored, so a reply shows what it was understood as, and how.

const INTENT_TEXT: Record<string, string> = {
  taken: "Taken",
  not_yet: "Not yet",
  help: "Asked for help (SOS)",
  refill: "Refill",
  unknown: "Unclear: sent to family",
  stop: "STOP",
  consent_yes: "Yes to reminders",
  consent_no: "No to reminders",
};

const SOURCE_TEXT: Record<string, string> = {
  button: "tapped a button",
  safety_net: "emergency word, no AI",
  llm: "understood by AI",
  llm_low_confidence: "AI unsure",
  llm_failed: "AI failed",
  rule: "rule",
};

// How far a message got (`reach` in backend/app/services/outbox.py).
const STATUS_TEXT: Record<string, string> = {
  queued: "on its way",
  waiting: "not opened yet",
  opened: "opened",
  sent: "sent",
  failed: "not delivered",
};

export function replyText(item: MessageLogItem): string {
  if (item.kind === "command") return "Connected their chat";
  const intent = item.intent ? (INTENT_TEXT[item.intent] ?? item.intent) : "Reply";
  const source = item.intent_source ? SOURCE_TEXT[item.intent_source] ?? item.intent_source : "";
  return source ? `${intent} (${source})` : intent;
}

export default function MessageLog({ parentId }: { parentId: string }) {
  const [items, setItems] = useState<MessageLogItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const log = useRef<HTMLUListElement>(null);

  // Opens at the newest message, like a chat. This scrolls the list only, never the page.
  const count = items?.length;
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [count]);

  useEffect(() => {
    const load = () => api<MessageLogItem[]>(`/parents/${parentId}/messages?limit=30`)
      .then((found) => { setItems(found); setError(null); }).catch((e: ApiError) => setError(e.detail));
    load();
    const timer = setInterval(load, 30_000);
    return () => clearInterval(timer);
  }, [parentId]);

  if (error) return <ErrorNote>{error}</ErrorNote>;
  if (!items) return <Loading />;
  if (items.length === 0) return <p className="muted">No messages yet.</p>;
  // Oldest at the top, like a chat.
  return (
    <ul className="message-log" ref={log}>
      {[...items].reverse().map((item, i) => item.direction === "out" ? (
        <li key={i} className={`bubble bot${item.status === "failed" ? " failed" : ""}`}>
          {item.text}
          <span className="meta">
            Bot · {whenText(item.at)} · {STATUS_TEXT[item.status ?? ""] ?? item.status}
            {item.error && `: ${item.error}`}
          </span>
        </li>
      ) : (
        <li key={i} className="bubble me">
          {replyText(item)}
          <span className="meta">Parent · {whenText(item.at)}</span>
        </li>
      ))}
    </ul>
  );
}
