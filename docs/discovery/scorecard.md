# Problem scorecard (gate: 12 or more out of 16)

Fill this in after session 2. Score each line 0, 1 or 2, **using evidence from the notes**, not hopes. Write the evidence next to each score.

| Criterion | 2 points | 0 points | Score | Evidence (link to the notes) |
|---|---|---|---|---|
| Real user | A named person who will try it | Nobody | **0** | Simulated customer ([brief](simulated-customer-brief.md)). No real person will try it; the developer plays the roles in testing. |
| Frequency | Daily or weekly | Once a year | **2** | Doses twice a day, every day ([session 1](session-1.md), section 2) |
| Messy data | Scans, mixed formats, typos | A clean CSV | **2** | Handwritten and printed prescriptions with abbreviations and crossed-out doses; Romanised Hindi and emoji replies ([session 1](session-1.md), section 3). Datasets are synthetic but carry these problems. |
| Existing system | Connects to a tool they already use | A standalone app | **1** | Telegram, which P1 doesn't use (WhatsApp was blocked by Meta). Not standalone, but a one-time install ([session 1](session-1.md), section 9) |
| Clear metric | Time, errors or backlog can be counted | "Better experience" | **2** | Minutes from a missed dose to E1 knowing, and share of doses known by 21:00, both countable from system logs ([session 2](session-2.md), section 4) |
| AI is necessary | Unstructured text, documents or judgement calls | A plain form would do | **2** | Reading handwritten prescriptions; free-text Hinglish replies. Rules missed emergencies that the model caught ([FINDINGS.md](../../evals/FINDINGS.md)) |
| Risk to manage | A wrong action has a cost, so approval is needed | No consequences | **2** | E1's biggest fear is a wrong reminder ([session 2](session-2.md), section 3); approval before any reminder |
| Fits the timeline | One workflow, one user group | A whole platform | **1** | The core is one workflow (prescription → reminders → replies → alerts). Version 2 (19 Dec) adds three roles, a chat assistant and lab reports in the same 2 weeks: more than one workflow, but not a platform. Was 2 before v2. |
| **Total** | | | **12/16** | |

**Result:** Pass (12/16, gate is 12), **with a simulated customer**. First scored 13/16 on 16 Dec 2026; rescored 12/16 on 19 Dec 2026 for the v2 scope.

If it fails, don't start coding. Change the scope (or the customer) and score it again. Record what changed and why here:

- 16 Dec 2026: customer changed from the developer's own family to a **simulated customer** (developer's decision). "Real user" drops to 0 and "existing system" is 1 because of the switch to Telegram.
- Scored after product code already existed (code started before gate 1; see COMPLIANCE.md, open risks).
- 19 Dec 2026: **version 2 scope** (developer's decision, after the mentor stressed guardrails): three logins, a chat assistant, caregiver uploads, lab reports, stock and an SOS alarm. "Fits the timeline" drops from 2 to 1, so the total is 12/16, exactly on the gate. The simulated sessions didn't cover the caregiver or the chat; those are scope decisions, recorded in [SCOPE.md](../SCOPE.md), not findings.
- 22 Dec 2026: Telegram is **off for now** (developer's decision, SCOPE S19), and all messages stay in the app's own chat. A standalone app scores 0 on "existing system", so **while it is off the total is 11/16, one below the gate**. The 12/16 above counts on Telegram, or another tool the user already uses, being connected at submission.
