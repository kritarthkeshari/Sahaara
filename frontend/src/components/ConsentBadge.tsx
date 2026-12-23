import { BellOff, BellRing, Hourglass, type LucideIcon } from "lucide-react";
import { Badge, type Tone } from "../ui";

// Whether the parent has said yes to reminders. Nothing is sent before that.

const TEXT: Record<string, { tone: Tone; icon: LucideIcon; text: string }> = {
  granted: { tone: "ok", icon: BellRing, text: "Reminders on" },
  pending: { tone: "warn", icon: Hourglass, text: "Waiting for consent" },
  refused: { tone: "bad", icon: BellOff, text: "Reminders off" },
};

export default function ConsentBadge({ status }: { status: string }) {
  const { tone, icon, text } = TEXT[status] ?? { tone: "neutral" as const, icon: Hourglass, text: status };
  return <Badge tone={tone} icon={icon}>{text}</Badge>;
}
