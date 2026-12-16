# Parent call sheet (read it off your phone)

> **Not used (16 Dec 2026).** The developer chose a simulated customer instead of their own family; see [simulated-customer-brief.md](simulated-customer-brief.md).

Two short talks with your parent (P1), on two different days, plus one count
each night. The longer scripts are [session-1-script.md](session-1-script.md),
[session-2-script.md](session-2-script.md) and [own-family-guide.md](own-family-guide.md);
this sheet is the short version.

**While talking:** write their **exact words** (Hindi as they said it), not your summary.
Anything that surprises you or contradicts [hypotheses.md](hypotheses.md) goes under
"Surprises". No names, city, doctor or hospital in anything you write.

---

## Tonight, alone (15 min): your own "before" evidence
1. Open your phone's call history. For each of the **last 7 days**, count the calls to P1
   and how many were mainly to check on medicines or health. Do the same for chat messages.
2. Write the counts in [earner-self-report.md](earner-self-report.md). Counts from the call
   history only. If a day isn't clear, write "unclear"; don't guess.

## Talk 1 (15–20 min): how it works today. Don't describe the app.
1. "Aap din mein kitni dawaiyan lete hain? Kab kab?"
2. "Dawai ka time kaise yaad rehta hai?"
3. "Pichhli baar kab dawai bhooli thi? Kya hua tha?"
4. "Strip khatam ho jaaye toh kya karte ho? Mujhe kab batate ho?"
5. "Mera din mein phone karna aapko kaisa lagta hai? Kabhi pareshaan karta hai?"
6. "Phone par aap kya kya karte ho: message padhna, button dabana, voice note, type karna?"
   **Ask them to show you** sending a voice note or replying to a message.
7. "Aapke phone mein Telegram hai? Kabhi use kiya hai?" Write exactly: already uses it /
   has it but never opened / doesn't have it.
8. "Agar tabiyat kharab ho, sabse pehle kise phone karte ho? Paas mein kaun aa sakta hai?"
9. "Agar aapne dawai le li ho, toh message mein kya likhoge ya bologe?" Get 3–5 ways they'd say it.
10. Ask to see the medicine box or strip and the prescription. Note: handwritten or printed,
    short forms (BD, 1-0-1), language. **Don't photograph it into the repo.**

**That evening:** copy [notes-template.md](notes-template.md) to `session-1.md` and fill it in.

## Talk 2 (15 min, next day): check what you understood, agree the metric
1. Play it back in Hindi: "Maine yeh samjha… sahi hai?" Let them correct you; note the corrections.
2. Describe the idea neutrally: a Telegram message at dose time with "ले ली" / "अभी नहीं"
   buttons; if there's no reply or something worrying, I get an alert. You can show the test
   reminder on your own Telegram. Ask: "Kya aap yeh button dabaoge? Kya pareshaani hogi?"
3. Collect **5–10 replies in their own words** (typed or spoken). These are real samples:
   keep them in `Desktop/carebridge-private/`, never in the repo.
4. Consent for the pilot: their Telegram chat and medicine times are stored on a server in
   Singapore for this project only and deleted after; they can type STOP anytime. Note their answer.
5. **Agree the metric out loud:** "Main dawai ke liye check karne ke phone kam karna chahta hoon;
   dekhte hain kaam karta hai ya nahi." The metric is check-in calls per day, before vs after.
   Write down that it was agreed, and the date.

**That evening:** `session-2.md` from the template, then score [scorecard.md](scorecard.md)
honestly (gate: 12 or more out of 16). If Telegram is new to them, "existing system" is 1, not 2.

## Every night until the pilot ends: the call log
From your call history, add one line per check-in call or message to the
[call log](call-log-template.md). Keep the raw log in `Desktop/carebridge-private/`; only the
daily totals go into the case study. A forgotten day is marked "missed", never filled in later.

---

When the notes are written, tell Claude "notes are in". Claude can then check them against
the hypotheses, draft the problem statement from **your** notes, update SCOPE section 1 and
COMPLIANCE, and turn the reply samples into anonymised eval cases.
