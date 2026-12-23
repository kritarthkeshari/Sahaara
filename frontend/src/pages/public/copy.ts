import {
  ChartLine, ClipboardList, Leaf, MessageCircle, Package, ScanText, ShieldCheck, Siren,
  Stethoscope, UserCheck, type LucideIcon,
} from "lucide-react";

// The words the public pages share. They say only what the app really does (docs/SCOPE.md),
// and claim no numbers: nothing here has been measured with real families.

export type Point = { icon: LucideIcon; title: string; text: string };

export const FEATURES: Point[] = [
  { icon: MessageCircle, title: "One chat for everything",
    text: "Reminders, replies and alerts all arrive in the app's chat. One tap answers a reminder." },
  { icon: Siren, title: "SOS that keeps ringing",
    text: "A help button and words like “chest pain” raise an alarm that rings until someone answers." },
  { icon: ScanText, title: "Prescriptions and lab reports",
    text: "Upload a photo. The AI reads it, and nothing is saved until you check and approve it." },
  { icon: ClipboardList, title: "Medical history",
    text: "Allergies, conditions, operations and every medicine, with since when and what for." },
  { icon: ChartLine, title: "Trends at a glance",
    text: "Doses taken over time, and lab values against the range each lab printed." },
  { icon: Package, title: "Stock and days left",
    text: "See how many days of each medicine are left before it runs out." },
  { icon: Stethoscope, title: "Doctor visit sheet",
    text: "One page to print for the doctor, made only from the records you already have." },
  { icon: Leaf, title: "Home remedies, checked",
    text: "Tips from public health pages, each compared with your parent's medicines and allergies." },
];

export const PROMISES: Point[] = [
  { icon: UserCheck, title: "You approve what the AI reads",
    text: "Nothing the AI reads from a photo reaches your parent or the charts until you approve it." },
  { icon: ShieldCheck, title: "Rules raise alerts",
    text: "Fixed rules decide every alert. Emergency words are caught before the AI sees a message." },
  { icon: MessageCircle, title: "Their words stay theirs",
    text: "What your parent types isn't stored, except the words in an alert that a person has to read." },
];
