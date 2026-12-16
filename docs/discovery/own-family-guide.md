# Running discovery with your own family

> **Not used (16 Dec 2026).** The developer chose a simulated customer instead of their own family; see [simulated-customer-brief.md](simulated-customer-brief.md).

**Setup chosen (16 Dec 2026):** you (Kritarth) are the **earner**, and your parent is the **parent user**, a real person who will receive the Telegram messages and try it live (WhatsApp was blocked by Meta, see SCOPE section 4). That's allowed under the guidelines ("a real person or small organisation with a repetitive, painful task"), as long as it's **disclosed** and the evidence is real.

## The big risk: bias
When you are the customer, it's easy to "discover" exactly what you already planned to build. Reviewers know this. Counter it in four ways:
1. **Your parent's voice leads.** The parent sessions are the main discovery. Write their exact words.
2. **Use objective evidence for yourself**, not memory: your phone's call history, your WhatsApp chat, the real prescription.
3. **Write down where you were wrong.** Every assumption in [hypotheses.md](hypotheses.md) that your parent rejects goes into the notes under "Surprises". A discovery with no surprises looks fake.
4. **Optional but strong: one 15-minute check with another earner** (a friend or colleague who lives away from a parent). It shows the problem isn't only yours. Use session 1, part A, questions 4–7 and 15–18.

## Disclosure (use this wording everywhere)
- **Case study:** "Built for my own family: I'm the earner who lives away, and my [mother/father] is the parent user. Discovery was run as two sessions with my parent plus my own call-log and workflow evidence."
- **Resume line:** "(FDE-style, built for and piloted with my family)"
- Never write that it was used by "users" or "families" (plural) unless it really was.

## Plan

### Day 1, step 1: your own evidence (about 45 min, alone)
Fill in [earner-self-report.md](earner-self-report.md). Its key step:
- **Open your phone's call history and WhatsApp chat with your parent, and count the past 7 days.** That's real "before" data from records, not memory. Tag each call as health check or not, honestly.
- From today, keep the [call log](call-log-template.md) for yourself.

### Day 1, step 2: parent session 1 (20–30 min)
Use [session-1-script.md](session-1-script.md), **part B**, plus these extra questions:
- "Mera din mein phone karna aapko kaisa lagta hai? Kabhi pareshaan karta hai?" *(How do my calls feel? Ever annoying?)*
- "Dawai ki strip khatam ho jaaye toh aap kya karte ho? Mujhe kab batate ho?" *(When a strip runs out, what do you do, and when do you tell me?)*
- "Pichhli baar kab dawai bhooli thi? Kya hua tha?" *(Last missed dose, what happened?)*
- **Watch them do it:** ask them to show you the medicine box or strip, the prescription, and how they send a WhatsApp voice note and tap a reply.
- "Agar koi emergency ho, toh paas mein kaun aa sakta hai?" *(Who nearby can come in an emergency?)* That's your candidate helper.

If your other parent or a sibling is around, include them briefly. That's useful evidence too.

### Day 2: parent session 2 (20 min)
Use [session-2-script.md](session-2-script.md), adapted:
- Play back what you learned, in their language, and let them correct it
- Describe the idea in sections 3–4 neutrally. **Show a quick paper sketch** (or the test reminder on your own Telegram) of the reminder with two buttons, and ask whether they'd press it.
- Collect **5–10 example replies in their own words** (typed or voice). These seed the E2 dataset (anonymise them, and never commit originals).
- Ask for consent for the live pilot (section 6, question 16), and explain STOP
- **Agree the metric.** Since you're the earner, agree it with yourself *and* say it out loud to your parent ("I'll call you less to check on medicines; let's see if that works"). Write it down.

### Same evenings
- [notes-template.md](notes-template.md) → `session-1.md`, `session-2.md`
- [scorecard.md](scorecard.md) after session 2. **Gate: 12 or more out of 16.**
- Update section 1 of [../SCOPE.md](../SCOPE.md)

## Privacy reminders (stricter, because it's your family)
- Notes say **E1 (earner) and P1 (parent)**. No names, city, doctor or hospital, even though it's you.
- Your parent's real prescription and reply samples stay in `Desktop/carebridge-private/`. **Never in the repo**, not even blurred.
- The demo account uses a **synthetic parent** with synthetic medicines. The real pilot data is deleted after the program; mention that in the runbook.
