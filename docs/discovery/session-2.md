# Session 2 notes: confirm, agree the metric

> **SIMULATED SESSION.** Written by the developer with an AI assistant, answering
> [session-2-script.md](session-2-script.md) in character from the
> [simulated customer brief](simulated-customer-brief.md). **No real person or mentor took
> part.** Quotes are fictional; numbers are persona attributes, not measurements.

| | |
|---|---|
| Date written | 16 Dec 2026 |
| Who | E1 (earner) and P1 (parent), both simulated |
| Format | Simulated, from the persona brief |

## 1. Play-back corrections
- Workflow from [session 1](session-1.md) accepted, with one correction from E1: the night
  call matters more than the morning one, because that's when misses come out.
- P1 corrects the framing: "Main bhoolta kam hoon, strip khatam ho jaati hai." Forgetting
  is less common than running out (see session 1, surprises).

## 2. Problem statement (final, simulated)
> I live far from my father, who lives alone. I call him twice a day just to ask whether he
> took his medicines, and I still find out about a missed dose or an empty strip hours or
> days late. He finds being asked every day tiring.

## 3. Reaction to the idea
- **Worries (E1):** "Agar message galat dawai bata de toh?" A wrong reminder is the biggest
  fear. And: "Agar papa reply hi na karein toh?"
- **Buttons (P1):** would press a big button, and would also sometimes just type "le li"
  or send a thumbs-up. Needs E1's help once to install Telegram and tap Start.
- **Approving the medicine list (E1):** reassuring, not a chore, *if* it's one screen and
  only when the prescription changes. "Main khud dekh lunga, phir bhejna."
- **Emergency alerts:** E1 always; H1 (neighbour) only for a real emergency, never for
  routine misses.
- **Never do:** remind a medicine E1 hasn't approved; message anyone outside the family;
  nag P1 again and again.

How the current design answers this (no change needed):
- Nothing reaches P1 until E1 approves the extracted list (guardrail, requirement 6).
- One reminder and one follow-up per dose, then an alert to E1; no repeated nagging.
- SOS goes to every family member including the helper; missed doses and unclear replies go
  to the owner only.
- A thumbs-up or "ok" is ambiguous. The intent dataset labels a bare "👍" as `taken`
  (case intent-023, tagged ambiguous); in the live app the model decides, and below 0.70
  confidence it goes to E1 instead. Whether that's the right behaviour is a candidate for the
  feedback loop (requirement 9).

## 4. Success metric: agreed (with the simulated customer)
- **Primary:** time from a missed dose to E1 knowing, in minutes. After: from system logs
  (the dose time to the missed-dose alert). Before: the persona says "the night call or
  later"; that's a persona statement, **not a measured baseline**, and must be reported
  that way.
- **Secondary:** share of each day's doses whose status is known by 21:00, from system logs.
- E1 (fictional quote): "Mujhe usi din pata chal jaaye, agle din nahi. Bas itna."
- Why not check-in calls per day: it needs a real earner's call log. There is no real
  earner, so it can't be measured honestly.
- Baseline measured from: none (simulated). The "after" numbers will come from a simulated
  pilot run by the developer on Telegram with the synthetic demo family.

## 5. Sample data
- No real samples (no real customer). The datasets are synthetic by design:
  [rx](../../evals/datasets/rx/README.md) (handwriting-style, abbreviations, crossed-out
  doses, bills) and [intent](../../evals/datasets/intent/README.md) (Romanised Hindi,
  emergencies, ambiguous replies). The persona's reply style above matches them.
- Emoji-only replies are already covered (for example intent-022 "✅", intent-023 "👍",
  intent-112 "😊").

## 6. Consent and next steps
- Data on a server in Singapore for the project only: accepted by the simulated customer.
  There is no real personal data in this project at all.
- Demo and go-live are simulated by the developer playing E1 and P1 on Telegram.
- Message from the customer (submission pack): not possible with a simulated customer. The
  case study states the customer was simulated instead.

## 7. Surprises
- E1's fear is a **wrong** reminder more than a missed one, which supports keeping the
  approval step strict.
- P1 wants fewer questions, not more; one follow-up then silence is the right default.

## 8. Open questions
- Should "ok" or a thumbs-up count as taken right after a reminder? (Feedback-loop candidate.)
- Refill reminders from stock counts (stretch goal) would address the real cause of misses.
