"""Request and response shapes for the API (validated by Pydantic)."""

import re
import uuid
from collections import Counter
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.lab_tests import TESTS, RangePosition, TestKey
from app.services.medical_history import check_partial_date, ends_before_start

PHONE_RE = re.compile(r"^\+?[1-9]\d{9,14}$")
Slot = Literal["morning", "afternoon", "night"]
Weekday = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def check_phone(value: str) -> str:
    value = value.replace(" ", "").replace("-", "")
    if not PHONE_RE.match(value):
        raise ValueError("phone must look like +919800000001")
    return value


# --- Families and parents ----------------------------------------------------

class FamilyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    owner_name: str = Field(min_length=1, max_length=100)


class ParentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str
    language: Literal["hi", "en"] = "hi"
    morning_time: time = time(8, 0)
    afternoon_time: time = time(14, 0)
    night_time: time = time(21, 0)

    _phone = field_validator("phone")(check_phone)


class ParentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    phone: str
    language: str
    consent_status: str
    morning_time: time
    afternoon_time: time
    night_time: time


class FamilyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    role: str  # the current user's role in this family: owner (the earner) or caregiver
    parents: list[ParentOut]


# --- Logins and roles (v2, S10) ---------------------------------------------------

class RoleOut(BaseModel):
    role: Literal["earner", "caregiver", "parent"]
    family_id: uuid.UUID
    family_name: str
    parent_id: uuid.UUID | None = None
    parent_name: str | None = None


class MeOut(BaseModel):
    user_id: uuid.UUID
    phone: str
    roles: list[RoleOut]
    telegram: bool  # False: messages come in the app's chat, and Telegram is hidden


class ConsentRequest(BaseModel):
    granted: bool


class CaregiverCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str

    _phone = field_validator("phone")(check_phone)


class MemberOut(BaseModel):
    id: uuid.UUID
    name: str
    role: str  # owner (the earner) or caregiver
    phone: str
    telegram_connected: bool
    has_login: bool


# --- Prescriptions -------------------------------------------------------------

class PrescriptionOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID
    status: str
    created_at: datetime
    prompt_version: str | None
    # The AI's reading, with `needs_review` added to each low-confidence medicine.
    extracted: dict | None
    approved: dict | None
    approved_at: datetime | None


class ApprovedMedicine(BaseModel):
    """One medicine as the earner approved it (after any edits).

    The checks here stop a schedule that can't work from being saved, for
    example a daily medicine with no time, or an SOS medicine with a reminder.
    """

    name: str = Field(min_length=1, max_length=120)
    strength: str | None = Field(default=None, max_length=40)
    form: str | None = Field(default=None, max_length=20)
    units_per_dose: float | None = Field(default=None, gt=0, le=20)
    frequency: Literal["daily", "weekly", "as_needed"]
    timings: list[Slot] = []
    days_of_week: list[Weekday] = []
    duration_days: int | None = Field(default=None, gt=0, le=3650)
    instructions: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def schedule_makes_sense(self):
        if len(set(self.timings)) != len(self.timings):
            raise ValueError(f"{self.name}: a time of day is listed twice")
        if self.frequency == "as_needed":
            if self.timings or self.days_of_week:
                raise ValueError(f"{self.name}: as-needed (SOS) medicines can't have reminder "
                                 "times")
        else:
            if not self.timings:
                raise ValueError(f"{self.name}: choose at least one time of day")
            if self.frequency == "weekly" and not self.days_of_week:
                raise ValueError(f"{self.name}: choose the day for a weekly medicine")
            if self.frequency == "daily" and self.days_of_week:
                raise ValueError(f"{self.name}: daily medicines don't take days of the week")
        return self


class ApproveRequest(BaseModel):
    medicines: list[ApprovedMedicine] = Field(min_length=1)
    # The earner's answers to the safety check (S17).
    stop_medicine_ids: list[uuid.UUID] = []  # current medicines to stop
    allergy_confirmed: bool = False  # needed when a medicine matches a recorded allergy


class CheckMedicine(BaseModel):
    """A row of the review screen, maybe half-filled: enough to compare, not to approve."""

    name: str = Field(min_length=1, max_length=120)
    strength: str | None = None
    units_per_dose: float | None = None
    frequency: str | None = None
    timings: list[Slot] = []


class CheckRequest(BaseModel):
    medicines: list[CheckMedicine]


class AllergyWarningOut(BaseModel):
    medicine: str
    allergy: str
    reason: str


class CurrentMedicineOut(BaseModel):
    id: uuid.UUID
    name: str
    strength: str | None
    status: Literal["same", "changed", "missing"]
    matched: str | None  # the medicine on the new prescription
    changes: list[str]


class CheckOut(BaseModel):
    allergies: list[str]  # every recorded allergy, matched or not
    warnings: list[AllergyWarningOut]
    current: list[CurrentMedicineOut]


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slot: str
    time_of_day: time
    days_of_week: list[str]


class MedicineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    strength: str | None
    form: str | None
    units_per_dose: float | None
    frequency: str
    instructions: str | None
    start_date: date
    end_date: date | None
    source: str
    prescription_id: uuid.UUID | None
    schedules: list[ScheduleOut]


# --- Doses and alerts (dashboard) -------------------------------------------------

class DoseEventOut(BaseModel):
    id: uuid.UUID
    medicine_name: str
    strength: str | None
    slot: str
    scheduled_at: datetime
    status: str
    reminded_at: datetime | None
    followed_up_at: datetime | None
    resolved_at: datetime | None
    # web_chat, web_parent, web_caregiver, web_earner or telegram (None until taken)
    confirmed_via: str | None = None


class AdherenceDay(BaseModel):
    """One day of doses for the adherence chart, in the parent's time zone."""

    day: date
    taken: int
    missed: int  # no reply after the follow-up (unconfirmed) or not taken
    not_sent: int  # reminder not sent because it was too late (skipped)
    pending: int  # still to come or waiting for a reply


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_id: uuid.UUID
    kind: str
    status: str
    details: dict
    created_at: datetime
    acknowledged_at: datetime | None
    resolution: str | None = None


class AcknowledgeRequest(BaseModel):
    # SOS only: how it ended. Other alerts ignore it.
    resolution: Literal["on_it", "false_alarm"] = "on_it"


class AlarmContact(BaseModel):
    name: str
    role: str  # parent, owner or caregiver
    phone: str


class AlarmDelivery(BaseModel):
    member_name: str
    status: str  # how far it got: waiting, opened, sent, queued or failed (outbox.reach)
    error: str | None


class AlarmCall(BaseModel):
    """One time the parent asked for help."""

    text: str
    source: str  # telegram, web_button or web_chat
    at: datetime


class AlarmOut(BaseModel):
    """An open SOS for the full-screen alarm (S12)."""

    id: uuid.UUID
    family_id: uuid.UUID
    parent_id: uuid.UUID
    parent_name: str
    text: str
    source: str  # telegram, web_button or web_chat
    created_at: datetime
    again: list[AlarmCall]  # they asked again since then, the latest last
    notify_count: int
    contacts: list[AlarmContact]  # who to call, without the viewer
    deliveries: list[AlarmDelivery]  # the latest alert to each member


# --- Medicine stock (v2, S11) -------------------------------------------------------

class StockOut(BaseModel):
    medicine_id: uuid.UUID
    name: str
    strength: str | None
    tracked: bool
    units_left: float | None
    units_used: float | None  # since the last refill or count
    units_per_dose: float
    units_per_dose_assumed: bool  # True when the prescription didn't say (1 is used)
    daily_use: float | None
    days_left: int | None
    runs_out_on: date | None
    last_refill_at: datetime | None


class RefillRequest(BaseModel):
    units: float = Field(gt=0, le=1000)


class CountRequest(BaseModel):
    units: float = Field(ge=0, le=1000)


class MessageLogItem(BaseModel):
    """One line of a parent's conversation with the bot, for the dashboard."""

    direction: str  # "out" (we sent it) or "in" (the parent sent it)
    at: datetime
    kind: str  # out: reminder, follow_up, consent, ack; in: button, text, command
    text: str | None = None  # out: the message as the parent saw it. In: never stored.
    status: str | None = None  # out: how far it got (outbox.reach)
    error: str | None = None  # out: why it failed
    intent: str | None = None  # in: what we understood (taken, not_yet, help, ...)
    intent_source: str | None = None  # in: button, safety_net, llm, llm_low_confidence, rule


class RouteStatsOut(BaseModel):
    """One route of the API over the last 24 hours, or all of them together."""

    model_config = ConfigDict(from_attributes=True)

    route: str
    requests: int
    errors: int  # answered with 500 or higher
    slow: int  # took a second or longer
    avg_ms: float
    max_ms: int


class WorkerHealthOut(BaseModel):
    """The part that sends the reminders: does it still do its round every minute?"""

    model_config = ConfigDict(from_attributes=True)

    running: bool
    last_round_at: datetime | None
    took_ms: int | None
    failed_steps: list[str]


class OpsMetrics(BaseModel):
    """Requirement 8: LLM calls with latency, tokens and cost, and the error counts."""

    llm_calls: int
    llm_by_purpose: dict[str, int]
    llm_by_status: dict[str, int]
    latency_ms_avg: float | None
    latency_ms_p50: float | None
    latency_ms_p95: float | None
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cost_today_usd: float  # since midnight, India time
    daily_budget_usd: float | None  # at this point nothing calls the AI until midnight
    messages_by_status: dict[str, int]
    inbound_messages: int
    llm_errors: int
    failed_sends: int
    # SOS alarm (S12): how many, and minutes from SOS to the first acknowledgement.
    sos_alerts: int = 0
    sos_open: int = 0
    sos_false_alarms: int = 0
    sos_ack_minutes_median: float | None = None
    # The API's own requests, and the worker.
    all_requests: RouteStatsOut
    routes: list[RouteStatsOut]  # the 10 that need a look first
    worker: WorkerHealthOut


# --- The chat: messages (S19) and the assistant (S13) -------------------------------------

QUESTION_MAX_CHARS = 500  # one question
REPLY_MAX_CHARS = 2000  # an earlier answer, sent back as part of the history


class ChatLine(BaseModel):
    role: Literal["user", "assistant"]
    text: str

    @model_validator(mode="after")
    def check_text(self) -> "ChatLine":
        self.text = self.text.strip()
        limit = QUESTION_MAX_CHARS if self.role == "user" else REPLY_MAX_CHARS
        if not 1 <= len(self.text) <= limit:
            what = "a question" if self.role == "user" else "an earlier reply"
            raise ValueError(f"{what} must be 1 to {limit} characters")
        return self


class ChatRequest(BaseModel):
    """One question with the conversation so far. The browser keeps the history."""

    role: str = Field(max_length=20)  # earner or parent: checked against the login's roles
    family_id: uuid.UUID
    messages: list[ChatLine] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def ends_with_a_question(self) -> "ChatRequest":
        if self.messages[-1].role != "user":
            raise ValueError("the last message must be the question")
        return self


class ChatAlertOut(BaseModel):
    """The alert a message is about, for "I've seen it" and who already did."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str  # missed_dose, sos, unknown_reply or low_stock
    status: str  # open or acknowledged
    resolution: str | None  # SOS only: on_it or false_alarm
    seen_by: str | None
    seen_at: datetime | None


class ChatMessageOut(BaseModel):
    """One line of the chat with the bot (services/chatbox.Line)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sender: str  # bot or me
    at: datetime
    kind: str  # bot: reminder, follow_up, alert, consent, ack. me: button or text
    text: str | None  # None for "me": what a person types is never stored
    intent: str | None  # me: what it was understood to mean
    buttons: list[tuple[str, str]]  # (label, data); `data` goes back in POST /chat/tap
    taken: bool  # reminders: every dose on it is taken
    alert: ChatAlertOut | None


class ChatTap(BaseModel):
    role: str = Field(max_length=20)
    family_id: uuid.UUID
    data: str = Field(max_length=64)  # the tapped button's data, e.g. "t:<message id>"


class UnopenedOut(BaseModel):
    count: int


class ChatReply(BaseModel):
    # The assistant's answer. None when the bot's rules handled the message (a reply to a
    # reminder, STOP, an SOS): the bot's own answer is then the last one in `messages`.
    reply: str | None
    kind: str  # answer, not_found, refused, see_doctor, emergency, error, or reply
    guardrail: str | None  # which guardrail replaced the model's reply, if any
    sos_raised: bool
    message_id: uuid.UUID | None  # the line in `messages` that stands for what was typed
    messages: list[ChatMessageOut]  # the conversation with the bot as it now stands


# --- Lab reports (S14) ----------------------------------------------------------------

class LabReportOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID
    kind: str  # lab_report (read by the AI) or other (stored only)
    file_name: str
    mime_type: str
    status: str
    created_at: datetime
    prompt_version: str | None
    # The AI's reading, with `needs_review` added to each value to highlight.
    extracted: dict | None
    approved: dict | None
    approved_at: datetime | None


class ApprovedLabResult(BaseModel):
    """One value as the earner approved it (after any edits).

    Decimals as the database stores them (NUMERIC(10,3)): a value is copied as
    printed, so a fourth decimal place is refused rather than rounded away.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    test: TestKey
    value: Decimal = Field(gt=0, max_digits=10, decimal_places=3)
    unit: str = Field(min_length=1, max_length=20)
    ref_low: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=3)
    ref_high: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=3)

    @model_validator(mode="after")
    def range_makes_sense(self):
        if self.ref_low is not None and self.ref_high is not None and self.ref_low > self.ref_high:
            raise ValueError(f"{TESTS[self.test].name}: the range's low end is above its high end")
        return self


class LabApproveRequest(BaseModel):
    collected_on: date  # the sample date; the flow refuses a date after today
    results: list[ApprovedLabResult] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def each_test_once(self):
        counts = Counter(r.test for r in self.results)
        twice = [TESTS[key].name for key, n in counts.items() if n > 1]
        if twice:
            raise ValueError(f"A test is listed twice: {', '.join(twice)}")
        return self


class LabResultOut(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    test: str
    name: str  # the app's name for the test
    value: float
    unit: str
    ref_low: float | None
    ref_high: float | None
    collected_on: date
    position: RangePosition  # against the lab's own range: a label, never an alert
    charted: bool  # in the test's chart unit; a value in another unit is listed only


class LabTestOut(BaseModel):
    key: str
    name: str
    unit: str  # the chart unit


# --- Medical history (S15) --------------------------------------------------------------

def tidy(value: str | None) -> str | None:
    """Trim the text; an empty box means "not known"."""
    return (value or "").strip() or None


def past_date(value: str | None) -> str | None:
    value = tidy(value)
    if value is None:
        return None
    return check_partial_date(value, datetime.now(ZoneInfo("Asia/Kolkata")).date())


class HistoryEntryBody(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    since: str | None = None  # "2015", "2015-03" or "2015-03-10"
    until: str | None = None  # None: still true
    details: str | None = Field(default=None, max_length=500)

    _title = field_validator("title", mode="before")(lambda v: v.strip() if isinstance(v, str)
                                                     else v)
    _details = field_validator("details")(tidy)
    _dates = field_validator("since", "until")(past_date)

    @model_validator(mode="after")
    def in_order(self):
        if ends_before_start(self.since, self.until):
            raise ValueError("the end date is before the start date")
        return self


class HistoryEntryCreate(HistoryEntryBody):
    kind: Literal["condition", "allergy", "surgery", "past_medicine"]


class HistoryEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    since: str | None
    until: str | None
    details: str | None


class HealthProfileBody(BaseModel):
    blood_group: Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"] | None = None
    birth_year: int | None = Field(default=None, ge=1900)
    doctor_name: str | None = Field(default=None, max_length=100)
    doctor_phone: str | None = Field(default=None, max_length=20)
    hospital: str | None = Field(default=None, max_length=150)
    care_notes: str | None = Field(default=None, max_length=1000)

    _texts = field_validator("doctor_name", "doctor_phone", "hospital", "care_notes")(tidy)

    @field_validator("birth_year")
    @classmethod
    def not_in_the_future(cls, value: int | None) -> int | None:
        if value is not None and value > date.today().year:
            raise ValueError("the birth year is in the future")
        return value

    @field_validator("doctor_phone")
    @classmethod
    def looks_like_a_phone(cls, value: str | None) -> str | None:
        # Looser than check_phone: clinics often have a landline (0571-2400000).
        if value is not None and not re.fullmatch(r"\+?\d[\d -]{5,18}", value):
            raise ValueError("the doctor's phone can only have digits, spaces and dashes")
        return value


class MedicineBackground(BaseModel):
    taking_since: str | None = None
    condition_id: uuid.UUID | None = None

    _since = field_validator("taking_since")(past_date)


class HistoryMedicineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    strength: str | None
    instructions: str | None
    active: bool
    start_date: date  # reminders started in the app
    end_date: date | None
    taking_since: str | None  # as the family remembers it; may be long before start_date
    condition_id: uuid.UUID | None


class HistoryOut(BaseModel):
    profile: HealthProfileBody
    entries: list[HistoryEntryOut]
    medicines: list[HistoryMedicineOut]


# --- Home remedies (S18) ----------------------------------------------------------

class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    url: str


class RemedyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    title: str
    how: str
    why: str
    sources: list[SourceOut]


class RemedyNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    because: str  # as it stands in the records: "Glimepiride", "High blood pressure"
    reason: str
    source: SourceOut | None


class RemedySuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    remedy: RemedyOut
    helps: list[str]  # the parent's diagnoses it's for
    status: Literal["good", "weak", "ask", "avoid"]
    notes: list[RemedyNoteOut]


class SeeDoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    condition: str
    when: str
    source: SourceOut


class HomeRemediesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    suggestions: list[RemedySuggestionOut]
    see_doctor: list[SeeDoctorOut]
    no_remedies_for: list[str]  # diagnoses the list has nothing for
    medicines_without_rules: list[str]  # medicines the check doesn't know
    pages_read_on: date
