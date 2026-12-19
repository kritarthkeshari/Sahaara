# Simulated customer brief

> **SIMULATED. This is a fictional persona, not a real person.** Discovery for this
> project is a **simulated customer engagement** (decision 16 Dec 2026). The brief was
> written by the developer with an AI assistant, following
> [mentor-brief-template.md](mentor-brief-template.md). No real earner, parent or mentor
> was interviewed. Any number below is a **persona attribute**, not a measurement, and
> must never appear in the README, case study, eval report or resume as a finding.
>
> The persona is deliberately unlike the developer's own family.

| | |
|---|---|
| Persona (earner, E1) | 34, works full time as a QA lead at an IT services company in a metro city. Office hours plus evening calls with overseas clients. Only child. Lives about a day's train ride from the parent. |
| Parent (P1) | Father, 71, retired schoolteacher, widowed two years ago, lives alone in a small town. A part-time cook comes in the mornings. Conditions (generic): type 2 diabetes, high blood pressure, acidity. Takes 4 daily medicines at two times (morning after breakfast, night after dinner), plus a painkiller marked "SOS" (as needed). |
| Parent's phone skills | Android phone. Uses WhatsApp every day: reads messages, sends voice notes, types short Hindi in Roman letters ("ha le li", "thik hu"). Doesn't use Telegram; would install it if shown. Reading glasses needed for small text. |
| Language | Hindi first; understands simple English. Mixes both when typing. |
| Helper (H1) | A neighbour two houses away, retired, has a phone. Willing to be called in a real emergency; E1 doesn't want to bother him for routine things. |
| Today's workflow | E1 calls P1 in the morning and at night, and asks "dawai li?". If P1 doesn't pick up, E1 calls again, then calls the cook or the neighbour. E1 keeps the medicine list as a photo of the prescription in the phone gallery; when the doctor changes something, P1 reads it out on a call. |
| Frequency and effort (persona attributes) | Two planned check-in calls a day, more on days P1 sounds unwell or doesn't answer. Each call is short, but missed calls cause worry that lasts until P1 calls back. |
| Pain | Not knowing. A missed dose is usually found out at the night call, hours later. Last incident (fictional): P1 skipped the BP tablet for two days after a strip ran out and felt dizzy; E1 found out on the second evening. Running out of strips is noticed late. E1 has stepped out of client meetings to call back. |
| What must never happen | A wrong medicine or dose reminded. An emergency message missed or delayed. P1's health details reaching anyone outside the family. P1 feeling watched or nagged. |
| Data the persona can provide | Prescriptions: one handwritten by a local doctor (abbreviations BD, OD, 1-0-1, "SOS"), one printed from a hospital, and pharmacy bills. Replies: short Romanised Hindi, sometimes voice notes, sometimes just "ok" or a thumbs-up. |
| Success metric (persona's view) | "I want to know the same day, not the next day, if he missed a medicine, and not have to call just to ask." Measured as: time from a missed dose to E1 knowing, and the share of each day's doses whose status E1 knows by 21:00, both from system logs. |

## How this brief is used
- Both discovery sessions are written as **simulated sessions** answered from this brief
  ([session-1.md](session-1.md), [session-2.md](session-2.md)).
- The datasets were already synthetic ([intent](../../evals/datasets/intent/README.md),
  [rx](../../evals/datasets/rx/README.md)); the persona's reply style matches them.
- Live testing is done by the developer playing P1 and E1 on Telegram with the synthetic
  demo family. Results from that are reported as a **simulated pilot**.

## Change on 19 Dec 2026: version 2 roles (a scope decision, not a finding)

The v2 scope adds a **caregiver** login. For the demo and tests, the persona gains:

- **C1**: a caregiver who visits P1 every morning (for example a hired attendant or a relative
  nearby). C1 can upload prescriptions and lab reports, record refills, and mark a dose as given.
  C1 can't approve anything the AI read; only E1 can.

The simulated sessions (16 Dec) didn't include C1, the chat assistant or lab reports. They were
added by the developer after the mentor's advice on guardrails, so they're reported as scope
decisions, never as something the customer asked for.
