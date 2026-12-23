import { Check } from "lucide-react";
import type { ReactNode } from "react";
import { KIND_ICON } from "../alerts";
import { whenText } from "../time";
import type { ChatAlert, ChatKind, ChatMessage } from "../types";
import { Button } from "../ui";

// One line of the chat. Some lines come from the server (`message`): what the bot
// sent, and what a parent's answer was understood to mean. Others are only in this
// browser (`role` and `text`): the words someone typed, which are never stored, and
// the assistant's answers. A reply typed to the bot is both at once: the person's own
// words, and under them what they were understood as.
export type Line = {
  message?: ChatMessage;
  role?: "user" | "assistant";
  text?: string;
  kind?: ChatKind;
};

export type Resolution = "on_it" | "false_alarm";

// What a parent's answer was understood to mean (`intent` in the backend).
const UNDERSTOOD: Record<string, string> = {
  taken: "ले ली · Taken",
  not_yet: "अभी नहीं · Not yet",
  help: "मदद चाहिए · Asked for help",
  refill: "दवाई ख़त्म हो रही है · Medicine running out",
  unknown: "परिवार को भेजा · Passed to your family",
  stop: "संदेश बंद · Messages off",
  consent_yes: "हाँ · Yes",
  consent_no: "नहीं · No",
};

type Props = {
  line: Line;
  busy: boolean; // something is being sent, so the buttons wait
  onTap: (data: string) => void; // a button under a reminder
  onSeen: (alertId: string, resolution?: Resolution) => void; // an answer to an alert
};

export default function ChatBubble({ line, busy, onTap, onSeen }: Props) {
  const { message, text, kind } = line;

  if (line.role === "user" || message?.sender === "me") {
    const meaning = message?.intent ? (UNDERSTOOD[message.intent] ?? message.intent) : null;
    return (
      <div className="bubble me">
        {text ?? meaning}
        {text && meaning && <span className="meta">{meaning}</span>}
        {message && <span className="meta">{whenText(message.at)}</span>}
      </div>
    );
  }
  if (!message) return <div className={`bubble bot ${kind ?? ""}`}>{text}</div>;

  const openSos = message.alert?.kind === "sos" && message.alert.status === "open";
  const AlertIcon = message.alert && KIND_ICON[message.alert.kind];
  return (
    <div className={`bubble bot ${openSos ? "emergency" : ""}`}>
      {AlertIcon && <AlertIcon aria-hidden="true" />}
      {message.text}
      {message.taken && <Done>ले ली · Taken</Done>}
      {message.buttons.length > 0 && (
        <div className="bubble-actions">
          {/* "t:" is the button for "I took it": the one most reminders are answered with. */}
          {message.buttons.map(([label, data]) => {
            const took = data.startsWith("t:");
            return (
              <Button key={data} variant={took ? "primary" : "secondary"} icon={took ? Check : undefined}
                      disabled={busy} onClick={() => onTap(data)}>{label}</Button>
            );
          })}
        </div>
      )}
      {message.alert && <AlertAnswer alert={message.alert} busy={busy} onSeen={onSeen} />}
      <span className="meta">{whenText(message.at)}</span>
    </div>
  );
}

// What a line has come to, with a tick: "Taken", or who has seen the alert.
function Done({ children }: { children: ReactNode }) {
  return <span className="done"><Check aria-hidden="true" />{children}</span>;
}

// Under an alert: answer it, or see who already did. It's the same acknowledgement as on
// the family page and the SOS alarm, so answering in one place settles it everywhere.
function AlertAnswer({ alert, busy, onSeen }: { alert: ChatAlert } & Pick<Props, "busy" | "onSeen">) {
  if (alert.status !== "open") {
    return (
      <Done>{seenText(alert)}{alert.seen_at && ` · ${whenText(alert.seen_at)}`}</Done>
    );
  }
  return (
    <div className="bubble-actions">
      {alert.kind === "sos" ? (
        <>
          <Button variant="danger" disabled={busy} onClick={() => onSeen(alert.id, "on_it")}>I&apos;m on it</Button>
          <Button disabled={busy} onClick={() => onSeen(alert.id, "false_alarm")}>False alarm</Button>
        </>
      ) : (
        <Button disabled={busy} onClick={() => onSeen(alert.id)}>I&apos;ve seen it</Button>
      )}
    </div>
  );
}

function seenText({ seen_by, resolution }: ChatAlert): string {
  if (resolution === "refilled") return "Refilled";
  const who = seen_by ?? "Someone";
  if (resolution === "on_it") return `${who} is on it`;
  return resolution === "false_alarm" ? `${who}: false alarm` : `${who} has seen it`;
}
