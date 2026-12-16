# Hypotheses to test in discovery

_Drafted 16 Dec 2026 from [desk-research.md](desk-research.md). **These are guesses, not findings.** Each must be confirmed or rejected in sessions 1–2 with a real earner and parent (or a mentor playing them). Nothing here counts toward the discovery requirement until it's confirmed in session notes._

## Draft problem statement (to validate)
> An earner living in another city calls their parent several times a day just to check whether medicines were taken, and still learns about a missed dose, an empty strip or a fall late or not at all.

## Assumptions, ranked by risk

| # | Assumption | Why it matters | Test it in | If it's wrong |
|---|---|---|---|---|
| A1 | The parent uses WhatsApp daily and can tap a button | The whole design depends on it | Session 1, part B, question 5 (watch them) | Voice calls come back into scope, which won't fit 2 weeks. Pick a different family. |
| A2 | The earner makes **2 or more** check-in calls or messages a day about health | It's the success metric | Call log and session 1, question 6 | Switch the metric to "time to learn about a missed dose" |
| A3 | Missed doses happen at least weekly | Frequency score | Session 1, questions 15–16; parent interview, question 3 | The project weakens; refills or emergencies may be the real pain |
| A4 | Prescriptions are handwritten or messy enough to need AI | "AI is necessary" and messy data | Session 1, question 12 (see one) | If they're clean and printed, extraction still helps, but the AI score drops to 1 |
| A5 | The earner will approve the extracted schedule before reminders start | Guardrail design | Session 2, question 7 | Simplify the review screen. The approval step stays (it's mandatory). |
| A6 | The parent sometimes replies in free text or Hinglish instead of buttons | E2 reply eval and "AI is necessary" | Parent interview, question 8; session 2, question 6 | Keep the safety net; E2 then relies more on synthetic cases |
| A7 | ~~There's a local helper willing to get SOS alerts~~ **Revised after E1's context:** relatives exist nearby, but E1 is reluctant to ask favours often. So the helper should be contacted **only in a real emergency (SOS)**, never for routine misses or refills. | SOS feature; avoids helper fatigue | Session 2, question 8: ask P1 and P2 which relative they'd be comfortable having alerted, and for what | SOS goes to the earner only, and the earner decides whom to call |
| A12 | Some medicines are **"as needed"** (marked SOS or PRN on prescriptions, often pain relief) or **weekly**, not daily | Reminders must skip as-needed medicines, and the schedule must support weekly doses. "SOS" on a prescription means *as needed*, not an emergency. | Session 1: see both prescriptions and the medicine boxes | Daily-only schedules are enough |
| A13 | A parent with **stiff or painful hands** may find small buttons or typing hard and prefer voice notes | Affects whether buttons are enough, and makes the voice stretch goal more valuable | Session 1, part B, question 5: watch both parents reply on WhatsApp | Buttons are fine; voice stays a stretch goal |
| A10 | **Confirmed by E1: both parents** take daily medicines, so both are users: each may take medicines, and each could remind or confirm for the other | The data model already supports several parents per family; the pilot may cover two people | Session 1: who takes what, and does one manage the other's medicines? | Pilot with one parent only |
| A11 | Much of E1's distress is about **not knowing** ("are they OK today?"), not only about doses | Explains the call frequency; the right metric may be the calls | Session 1, parent question on calls; self-report section 7 | Keep the dose focus, but say in the case study that wider care is out of scope |
| A8 | Existing tools (TextMyPill and others) aren't already solving it for this family | Clone risk | Session 1, question 21 | Find out what they lack for *this* family; that becomes the differentiator |
| A9 | The family is OK with a live pilot storing medicine data in Singapore for 2 weeks | Feasibility and privacy | Session 2, question 16 | Pilot with synthetic data on test phones; the real-user score drops |

## Out of scope (even though it's real)
E1's wider problem is **physical support from 800 km away**: hospital visits, buying medicines, help at home. CareBridge does not solve that, and the case study must say so. If it comes up in sessions, note it as a "next step" (for example, connecting to a paid local attendant or pharmacy delivery) and **don't add it to the 2-week scope**. This is also the answer to interview question 9, "your user asks for a feature outside scope".

## Candidate metrics (agree **one** with the user in session 2)
1. **Primary candidate:** check-in calls or messages about health per day, from the earner's own log, before and after
2. Fallback: time from a missed dose to the earner knowing (before: from interviews or the log; after: from system logs)
3. System-only, secondary: the share of doses with a known status by 21:00

## Draft persona
The simulated path is in use again (16 Dec 2026): see [simulated-customer-brief.md](simulated-customer-brief.md). It's deliberately unlike the developer's family. Some rows above (A7, A10, A11, the out-of-scope note) came from the developer's own context while "own family" was the plan; the simulated sessions test each hypothesis against the persona instead (see the "Surprises" sections of [session-1.md](session-1.md) and [session-2.md](session-2.md)).

## Provisional scorecard (a hypothesis, **not** the gate)

| Criterion | Expected | Depends on |
|---|---|---|
| Real user | 0 | Simulated customer (was: own family) |
| Frequency | 2 | A3 |
| Messy data | 2 | A4, A6 |
| Existing system | 2 | A1 |
| Clear metric | 2 | A2 and agreement in session 2 |
| AI is necessary | 1–2 | A4, A6 |
| Risk to manage | 2 | Already supported by the design |
| Fits the timeline | 2 | Current 2-week scope |
| **Expected total** | **13–16** | |

The real gate is [scorecard.md](scorecard.md), filled in from session evidence only.
