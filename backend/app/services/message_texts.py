"""The words of every message, in one place (Hindi for the parent, English option).

`render(template, language, params, ref)` returns the text and the buttons.
A button is (label, callback_data). The app's chat and Telegram both send the
callback_data back when the button is tapped, so it says what was tapped and
which message it was on:

    "t:<message id>"  taken          "n:<message id>"  not yet
    "c:y" / "c:n"     consent yes / no
    "a:<message id>"  SOS seen, on it   "f:<message id>"  SOS was a false alarm

Emergency replies to the parent (ack_help, ack_sos_seen) are fixed text, written
here in advance and never by the AI.

Telegram allows 64 bytes of callback_data; a UUID message id is 36.
"""

Button = tuple[str, str]

TEXTS: dict[str, dict[str, str]] = {
    # The consent request names where the data is kept (the production database
    # is in Railway's Singapore region, SCOPE section 5), so the parent knows it
    # leaves India before saying yes. Change it here if the hosting region changes.
    # The parent's screen asks the same thing (frontend ParentHome.tsx, ConsentCard).
    "consent_request": {
        "hi": "नमस्ते! आपके परिवार ने आपके लिए दवाई की याद दिलाने वाले संदेश चालू किए हैं। "
              "आपकी जानकारी सिंगापुर के एक सर्वर पर रखी जाती है। "
              "क्या आप ये संदेश पाना चाहते हैं? आप कभी भी STOP लिखकर इन्हें बंद कर सकते हैं।",
        "en": "Hello! Your family has set up medicine reminders for you. Your information is "
              "kept on a server in Singapore. Would you like to receive these reminders? "
              "You can type STOP at any time to turn them off.",
    },
    "dose_reminder": {
        "hi": "दवाई का समय हो गया है।\n{medicines}\nदवाई लेने के बाद नीचे बटन दबाएँ।",
        "en": "Time for your medicine.\n{medicines}\nPlease tap the button after taking it.",
    },
    "dose_follow_up": {
        "hi": "क्या आपने यह दवाई ले ली?\n{medicines}",
        "en": "Did you take this medicine?\n{medicines}",
    },
    "ack_taken": {"hi": "धन्यवाद! दर्ज कर लिया ✅", "en": "Thank you! Noted ✅"},
    "ack_not_yet": {"hi": "ठीक है, थोड़ी देर में फिर पूछेंगे।",
                    "en": "Okay, we'll check again a little later."},
    "ack_help": {"hi": "आपके परिवार को खबर कर दी है। तकलीफ़ ज़्यादा हो तो 112 पर कॉल करें।",
                 "en": "Your family has been told. If it gets worse, call 112."},
    "ack_sos_seen": {"hi": "{who} ने आपका संदेश देख लिया है।",
                     "en": "{who} has seen your message."},
    "ack_unknown": {"hi": "आपका संदेश परिवार को भेज दिया है।",
                    "en": "Your message has been passed to your family."},
    "ack_consent_yes": {"hi": "धन्यवाद! अब दवाई के समय याद दिलाएँगे। बंद करने के लिए STOP लिखें।",
                        "en": "Thank you! Reminders will come at medicine times. "
                              "Type STOP to turn them off."},
    "ack_consent_no": {"hi": "ठीक है, कोई संदेश नहीं भेजा जाएगा।",
                       "en": "Okay, no messages will be sent."},
    # "Yes" works in both places: a button on the parent's screen, typed on Telegram.
    "ack_stop": {"hi": "संदेश बंद कर दिए गए हैं। फिर से चालू करने के लिए हाँ कहें।",
                 "en": "Messages are turned off. Say YES to turn them on again."},
    # To the family (English: the earner reads the dashboard in English).
    "member_linked": {"en": "Connected. CareBridge alerts for your family will come here."},
    "missed_dose_alert": {"en": "Missed dose: {parent_name} did not confirm the {time} dose "
                                "({medicines}). Please check on them."},
    "sos_alert": {"en": "🚨 SOS from {parent_name}: they asked for help.\nTheir message: "
                        "\"{text}\"\nPlease call them now: {phone}"},
    "sos_repeat": {"en": "🚨 Still not acknowledged: SOS from {parent_name} at {time}.\n"
                         "Their message: \"{text}\"\nPlease call them now: {phone}"},
    "sos_acknowledged": {"en": "✅ {who} has seen the SOS from {parent_name}: {resolution}."},
    "sos_ack_confirm": {"en": "Noted. Everyone else in the family has been told."},
    "low_stock_alert": {"en": "Running low: {parent_name}'s {medicine} has about {days_left} "
                              "day(s) left ({units_left} left). Please arrange a refill."},
    "unknown_reply_alert": {"en": "{parent_name} replied: \"{text}\"\nIt wasn't clear what it "
                                  "means, please take a look."},
    "link_invalid": {"en": "This link isn't valid any more. Please ask your family for a new "
                           "one.\nयह लिंक अब काम नहीं करता। परिवार से नया लिंक लें।"},
}

BUTTONS = {
    "consent_request": {"hi": [("हाँ", "c:y"), ("नहीं", "c:n")],
                        "en": [("Yes", "c:y"), ("No", "c:n")]},
    "dose_reminder": {"hi": [("ले ली ✅", "t:{ref}"), ("अभी नहीं", "n:{ref}")],
                      "en": [("Taken ✅", "t:{ref}"), ("Not yet", "n:{ref}")]},
}
BUTTONS["dose_follow_up"] = BUTTONS["dose_reminder"]
BUTTONS["sos_alert"] = {"en": [("I've seen it ✅", "a:{ref}"), ("False alarm", "f:{ref}")]}
BUTTONS["sos_repeat"] = BUTTONS["sos_alert"]

# How an acknowledgement is described to the rest of the family.
RESOLUTION_TEXT = {"on_it": "they're on it", "false_alarm": "it was a false alarm"}


def render(template: str, language: str, params: dict, ref: str | None = None,
           strict: bool = True) -> tuple[str, list[Button]]:
    """The words and buttons of a message. A detail missing from `params` is an error, or,
    with strict=False, the line that needs it is left out."""
    texts = TEXTS[template]
    lang = language if language in texts else next(iter(texts))
    values = dict(params)
    if isinstance(values.get("medicines"), list):
        meds = values["medicines"]
        # Reminders list one medicine per line; alerts fit them on one line.
        values["medicines"] = ("\n".join(f"• {m}" for m in meds) if template.startswith("dose_")
                               else ", ".join(meds))
    lines = []
    for line in texts[lang].split("\n"):
        try:
            lines.append(line.format(**values))
        except KeyError:
            if strict:
                raise
    buttons = [(label, data.format(ref=ref))
               for label, data in BUTTONS.get(template, {}).get(lang, [])]
    return "\n".join(lines), buttons


def render_stored(template: str, language: str, params: dict, ref: str | None = None
                  ) -> tuple[str, list[Button]]:
    """`render` for a message read back from the database. The text may have gained a detail
    since it was stored, so what can't be filled is left out. If nothing is left, or the
    template is gone, its name is shown: an old message never breaks the page."""
    if template not in TEXTS:
        return f"({template})", []
    text, buttons = render(template, language, params, ref, strict=False)
    return text or f"({template})", buttons
