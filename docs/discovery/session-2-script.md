# Session 2: confirm, agree the metric, collect samples (day 2, about 20–25 minutes)

**Goal:** leave with (1) a workflow they say is right, (2) **one success metric they agree to**, (3) sample data, (4) the "before" log running, and (5) the next dates booked.

---

### 1. Play back the workflow (5 min)
Read out your workflow from session 1 as numbered steps.
> "Here's what I understood. Tell me what's wrong or missing."

1. Did I get the steps right? What did I miss?
2. Is the number of check-in calls I noted (_N_ a day) realistic for a normal week?
3. Anything that happened since yesterday? (A missed dose, a refill, a worried call?)

### 2. Problem statement (3 min)
Read your draft, for example:
> "E1 calls P1 about _N_ times a day just to check medicines, and still learns about a missed dose late or not at all."

4. Is that accurate? How would you say it in your own words? *(Use their words in the final version.)*

### 3. Now describe the idea, briefly and neutrally (4 min)
> "One idea: your parent gets a Telegram reminder at each dose time with two buttons, 'Le li' and 'Abhi nahi'. If they don't reply, or say something worrying, you get a Telegram alert. (It's Telegram because WhatsApp's business API needs a registered company.) You'd upload a photo of the prescription, check what the system read from it, and approve it before any reminder goes out. A local helper could get emergency alerts."

5. What would worry you about this?
6. Would your parent actually press the buttons? What would they type or say instead?
7. **Would you approve the medicine list yourself before reminders start?** Is that too much effort, or reassuring?
8. Who should get emergency alerts besides you?
9. What should it **never** do? *(Compare with session 1's answer.)*

### 4. Agree the success metric (5 min) **(the gate needs this)**
Propose it, then let them change it:
> "If this works, the clearest change would be fewer check-in calls. Can we measure how many check-in calls or messages you make a day, about a week now and then about 5 days while using it?"

10. Is that the right thing to measure? Or is something else more important, such as how soon you learn about a missed dose, or worrying less?
11. Write down the agreed metric **in their words**, and read it back to them.
12. Confirm they'll keep the [call log](call-log-template.md) (they may have started yesterday). Show them how: one line per check-in, with time, reason and length.

Secondary metrics come from the system logs, so they need no effort from the user: the share of doses whose status is known by 21:00, and the time from a missed dose to the earner's alert.

### 5. Sample data (3 min)
13. "Could you share **photos of 3–5 prescriptions or pharmacy bills, with names and doctor details blurred**? I'll use them only to make realistic fake copies for testing. The real ones won't go online."
14. "Could you or your parent send me **10–20 example messages** of how they'd reply? 'Le li', 'baad mein', 'tablet khatam', and so on, typed or as voice notes."
15. Store these **outside the repo**. See the privacy rules in [README.md](README.md).

### 6. Consent and next steps (3 min)
16. "For the live test, your parent's Telegram chat and medicine schedule will be stored on a server in Singapore, only for this project, and deleted after. Is that OK? Your parent will also get a Telegram consent message (हाँ / नहीं buttons) and can type STOP at any time."
17. Book: **day 7 demo** (20 min) and **day 9 go-live** (15 min, with the parent), plus a quick check on day 13–14 to close the call log.
18. "When the project is done, could you send me a short WhatsApp message saying you used it?" *(The submission pack needs this.)*

---

## Same evening
- Fill in [notes-template.md](notes-template.md) as `session-2.md`
- Fill in [scorecard.md](scorecard.md). **12 or more out of 16 opens the gate to code.**
- Update section 1 of [../SCOPE.md](../SCOPE.md) with the final problem statement and agreed metric
