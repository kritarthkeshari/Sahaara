# WhatsApp message templates (to submit to Meta)

> **Not used (16 Dec 2026).** Meta blocked the WhatsApp test number until the business is verified, so messages go on Telegram instead. The live wording is in `backend/app/services/message_texts.py`. Kept for the record of the decision.

Messages that **start** a conversation (reminders, alerts) must use templates that Meta approved in advance, and approval can take days, so submit them on day 1. Replies sent within 24 hours of the parent's own message can be free text and need no template.

**Where:** Meta Business Manager → WhatsApp Manager → Message templates → Create template.
**Category:** **Utility** for all of them. They're transactional, never promotional. Utility costs much less than Marketing, and wrongly categorised templates get rejected or recategorised.
**Variables:** `{{1}}`, `{{2}}`, … Meta asks for a **sample value** for each; use the synthetic examples given, never real names.

> These are drafts. Adjust the wording after the parent sessions (language, tone, how your parents actually talk). Keep them short, polite and free of medical advice.

---

## 1. `consent_request` (to each parent, once)
**Hindi (hi):**
> Namaste {{1}} ji 🙏 {{2}} ne aapke liye CareBridge shuru kiya hai. Iske zariye aapko dawai ke samay WhatsApp par yaad dilaya jayega, aur aapke jawab {{2}} ko dikhenge. Kya aap iske liye haan kehte hain? Aap kabhi bhi STOP likh kar band kar sakte hain.

**English (en):**
> Hello {{1}} 🙏 {{2}} has set up CareBridge for you. You'll get WhatsApp reminders at your medicine times, and your replies will be shared with {{2}}. Do you agree? You can reply STOP at any time to turn it off.

- Quick-reply buttons: **"Haan, theek hai" / "Yes, I agree"** · **"Nahi" / "No"**
- Samples: {{1}} = `Sunita`, {{2}} = `Rahul`

## 2. `dose_reminder` (at each dose time)
**Hindi:**
> {{1}} ji, {{2}} lene ka samay ho gaya hai ({{3}}). Dawai lene ke baad neeche button dabaiye.

**English:**
> {{1}}, it's time for your {{2}} ({{3}}). Please tap a button after taking it.

- Quick-reply buttons: **"Le li ✅" / "Taken ✅"** · **"Abhi nahi" / "Not yet"**
- Samples: {{1}} = `Sunita`, {{2}} = `Amlodipine 5 mg, 1 tablet`, {{3}} = `8:00 AM`

## 3. `dose_followup` (60 minutes later, if no reply)
**Hindi:**
> {{1}} ji, kya aapne {{2}} le li? Kripya button dabakar bata dijiye.

**English:**
> {{1}}, have you taken your {{2}}? Please tap a button to let us know.

- Quick-reply buttons: same as `dose_reminder`
- Samples: {{1}} = `Sunita`, {{2}} = `Amlodipine 5 mg`

## 4. `missed_dose_alert` (to the earner)
**English:**
> CareBridge: {{1}}'s {{2}} dose ({{3}}) is not confirmed. No reply after the reminder and one follow-up. You may want to check in.

- No buttons, or one URL button: **"Open dashboard"** → `https://<app>.up.railway.app/alerts`
- Samples: {{1}} = `Sunita`, {{2}} = `Amlodipine 5 mg`, {{3}} = `8:00 AM`

## 5. `sos_alert` (to the earner, and to the chosen relative **only for SOS**)
**English:**
> 🚨 CareBridge urgent: {{1}} may need help. Their message: "{{2}}". Please call them now. Emergency card: {{3}}

**Hindi (for the relative):**
> 🚨 CareBridge: {{1}} ji ko madad ki zaroorat ho sakti hai. Unka sandesh: "{{2}}". Kripya turant unhe phone karein ya unke paas jaayein.

- Samples: {{1}} = `Sunita`, {{2}} = `chakkar aa raha hai`, {{3}}: a short link to the emergency card
- This is the only template a relative ever receives, which matches what you said about not asking relatives for routine favours.

## 6. `unclear_reply_alert` (to the earner)
**English:**
> CareBridge: {{1}} replied but we couldn't understand it: "{{2}}". Please check with them.

- Samples: {{1}} = `Sunita`, {{2}} = `woh wali baad mein`

---

## Approval tips
- No promotional words ("offer", "free", "best"). Keep it plainly transactional.
- Don't name health conditions in templates. Medicine names come in through variables.
- If a template is rejected, the reason usually says what to change. Edit and resubmit; it doesn't block the others.
- The free **test number** works only with recipients you verify yourself (up to 5): add yourself and both parents.
