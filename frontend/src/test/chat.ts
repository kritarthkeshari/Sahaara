import type { ChatMessage, ChatReply } from "../types";

// Lines of the chat, as the API returns them. All synthetic.

export const REMINDER = "दवाई का समय हो गया है।";

export const fromBot = (over: Partial<ChatMessage> = {}): ChatMessage => ({
  id: "m1", sender: "bot", at: "2026-12-17T02:30:00Z", kind: "reminder", text: REMINDER,
  intent: null, buttons: [], taken: false, alert: null, ...over,
});

export const fromMe = (over: Partial<ChatMessage> = {}): ChatMessage =>
  fromBot({ id: "me1", sender: "me", kind: "button", text: null, intent: "taken", ...over });

// A reminder that can still be answered.
export const asking = () =>
  fromBot({ buttons: [["ले ली ✅", "t:m1"], ["अभी नहीं", "n:m1"]] });

export const missedDose = (over: Partial<NonNullable<ChatMessage["alert"]>> = {}) => fromBot({
  id: "m2", kind: "alert", text: "Missed dose: Sunita did not confirm the 08:00 dose.",
  alert: { id: "a1", kind: "missed_dose", status: "open", resolution: null, seen_by: null,
           seen_at: null, ...over },
});

// POST /chat: the assistant's answer to a question.
export const answer = (text: string, over: Partial<ChatReply> = {}): ChatReply => ({
  reply: text, kind: "answer", guardrail: null, sos_raised: false, message_id: null,
  messages: [], ...over,
});
