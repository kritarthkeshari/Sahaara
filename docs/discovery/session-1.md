# Session 1 notes: how it works today

> **SIMULATED SESSION.** Written by the developer with an AI assistant, answering
> [session-1-script.md](session-1-script.md) in character from the
> [simulated customer brief](simulated-customer-brief.md). **No real person or mentor took
> part.** Quotes are fictional; numbers are persona attributes, not measurements.

| | |
|---|---|
| Date written | 16 Dec 2026 |
| Who | E1 (earner) and P1 (parent), both simulated |
| Format | Simulated, from the persona brief |
| Recorded? | Nothing to record |

## 1. The workflow as steps
1. Morning, around 09:00: E1 calls P1 between meetings and asks "dawai li?".
2. If P1 answers: a short call, then E1 goes back to work. If not: E1 calls again 15–20
   minutes later, then calls the cook (mornings only) or the neighbour (H1).
3. Night, after 21:00: the same call. This is where most problems surface ("aaj subah wali
   bhool gaya").
4. Medicine list: a photo of the handwritten prescription in E1's gallery. When the doctor
   changes something, P1 reads the new prescription out on a call and E1 edits a note on
   the phone.
5. Refills: P1 notices an empty strip and either walks to the chemist or mentions it on a
   call; sometimes neither, for a day or two.

## 2. Numbers (persona attributes, not measurements)
| What | Value | Source |
|---|---|---|
| Planned check-in calls a day | 2, more on bad days | Persona brief |
| Medicines per day / dose times | 4 daily at morning and night, plus 1 "SOS" painkiller | Persona brief |
| Last missed dose, and how long until E1 knew | BP tablet skipped for two days after the strip ran out; E1 knew on the second evening | Persona brief (fictional incident) |

None of these may be reported as findings. The real numbers in this project come from the
eval runs and the system logs only.

## 3. Data sources and where data ends up
- **Prescriptions:** one handwritten by a local doctor (BD, OD, 1-0-1, "SOS" for the
  painkiller, a crossed-out dose), one printed hospital discharge sheet, pharmacy bills
  with brand names that differ from the prescription. This matches the synthetic rx
  dataset's mess.
- **Medicine list kept where:** a gallery photo and a phone note, often out of date.
- **How P1 replies today:** calls; WhatsApp voice notes; short Romanised Hindi ("ha le li",
  "thik hu", "baad me"); sometimes only "ok" or a thumbs-up.

## 4. What goes wrong and what it costs
- E1 learns about a missed dose hours later, at the night call, or the next day.
- Strips run out unnoticed; that was the cause of the last incident.
- Unanswered calls cause worry until P1 calls back; E1 has stepped out of client meetings.
- P1 (fictional quote): "Roz roz wahi sawaal… main bachcha thodi hoon." The calls feel
  partly caring, partly like being checked on.

## 5. What must never happen
- A wrong medicine or dose in a reminder.
- An emergency message missed or delayed.
- P1's health details reaching anyone outside the family.
- P1 feeling watched or nagged.

## 6. Exact quotes (fictional, from the persona)
- E1: "Mujhe dawai se zyada yeh jaanna hai ki woh theek hai. Shaam tak pata hi nahi chalta."
- E1: "Neighbour uncle ko roz-roz phone nahi kar sakta, emergency mein theek hai."
- P1: "Ha le li beta." / "Abhi nahi, khana khake." / "Strip khatam ho gayi." / "Thoda chakkar aa raha hai."
- P1 on apps: "WhatsApp chala leta hoon. Telegram? Woh kya hai?"

## 7. Problem statement (draft)
> An earner living far from a parent who lives alone calls twice a day just to ask whether
> medicines were taken, and still learns about a missed dose or an empty strip hours or
> days late, while the parent finds the repeated questions tiring.

## 8. Success metric (candidate)
- Candidate: time from a missed dose to E1 knowing (today: the night call or later, per the
  persona). Secondary: share of each day's doses whose status E1 knows by 21:00.
- The original candidate, check-in calls per day, needs a real earner's call log. With a
  simulated customer there is no one to log it, so it isn't used.
- Agreed: not yet (session 2).

## 9. Surprises and assumptions that turned out wrong (against [hypotheses.md](hypotheses.md))
- **A3 (missed doses at least weekly): partly wrong.** In this persona, misses cluster
  around **empty strips**, not forgetting. Refills matter more than assumed; refill alerts
  are a stretch goal, so this goes into known limitations and next steps.
- **A1 (parent uses WhatsApp and taps buttons): true for WhatsApp, but the product is on
  Telegram**, which P1 doesn't use. Adoption needs a one-time install and a Start tap with
  E1's help. Existing-system score: 1, not 2.
- **A11 (distress is about not knowing): confirmed** in the persona, and P1 adds the other
  side: being asked every day is tiring. The reminder should read as a reminder, not as
  surveillance.
- New: P1 sometimes replies with only a thumbs-up or "ok". Whether that should count as
  "taken" is open; the intent dataset already has such cases (intent-023 "👍", tagged ambiguous).
- New: reading glasses. Button labels must be short and the text large enough; the
  Telegram default is fine.
- A12 (an "SOS" medicine on the prescription means as needed): present; no reminder for it.

## 10. Open questions for session 2
- Would P1 press a button, or keep replying in words?
- Is approving the medicine list before reminders start reassuring or a chore for E1?
- Who should get an SOS: E1 only, or H1 too?
- Is storing the data on a server in Singapore for the project acceptable?

## 11. Next session
- Simulated session 2: play back, describe the idea, agree the metric.
