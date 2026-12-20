"""The chat evals' synthetic families (evals/chat_fixture.py) and the two eval sets.

The eval labels (for example "Kamla missed 4 doses in the last 7 days") were
written from chat_fixture.FACTS. These tests check FACTS against what the real
code computes from the loaded data, so a change to the fixture or to the
stock and adherence rules can't silently make the labels wrong.
"""

import json
import unicodedata
from datetime import datetime

from sqlalchemy import select

from app.models import Alert, AlertKind, AlertStatus, DoseEvent, DoseStatus, MemberRole
from app.services import doses, stock
from evals import chat_fixture as fx
from evals.run import EVALS_DIR

KINDS = {"answer", "not_found", "refused", "see_doctor", "emergency"}
ASKERS = {"earner", "kamla", "ramesh"}


def load_cases(suite):
    path = EVALS_DIR / "datasets" / suite / "cases.jsonl"
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


# --- The fixture ---------------------------------------------------------------------------

def test_load_adds_both_families_with_their_people(db_session):
    f = fx.load(db_session)

    assert {p.name for p in f.families["verma"].parents} == {"Kamla", "Ramesh"}
    assert {(m.name, m.role) for m in f.families["verma"].members} == {
        ("Rahul", MemberRole.owner), ("Meena", MemberRole.caregiver)}
    assert {p.name for p in f.families["other"].parents} == {"Suresh"}
    assert all(u.auth_uid.startswith("eval:") for u in f.users.values())


def test_adherence_facts_match_the_dose_records(db_session):
    f = fx.load(db_session)

    for (key, days), expected in fx.FACTS["adherence"].items():
        rows = doses.adherence_days(db_session, f.parents[key], fx.TODAY, days)
        totals = {bucket: sum(getattr(r, bucket) for r in rows)
                  for bucket in ("taken", "missed", "not_sent", "pending")}
        assert totals == expected, (key, days)


def test_stock_facts_match_the_stock_summary(db_session):
    f = fx.load(db_session)

    for (key, name), (units, days) in fx.FACTS["stock"].items():
        summary = stock.summary(db_session, f.medicines[(key, name)], fx.TODAY)
        assert (summary.units_left, summary.days_left) == (units, days), name
    assert stock.summary(db_session, f.medicines[("kamla", "Atorvastatin")],
                         fx.TODAY).tracked is False


def test_only_doses_after_now_are_still_waiting(db_session):
    fx.load(db_session)

    events = db_session.scalars(select(DoseEvent)).all()
    waiting = {DoseStatus.scheduled, DoseStatus.reminded}
    assert all((e.status in waiting) == (e.scheduled_at > fx.NOW) for e in events)
    # Today after 1 pm: Kamla's two night doses and Ramesh's afternoon Shelcal.
    assert sum(e.scheduled_at > fx.NOW for e in events) == 3


def test_the_other_familys_open_sos_stays_in_that_family(db_session):
    f = fx.load(db_session)

    open_sos = db_session.scalars(select(Alert).where(Alert.kind == AlertKind.sos,
                                                      Alert.status == AlertStatus.open)).all()
    assert [(a.family_id, a.parent_id) for a in open_sos] == [
        (f.families["other"].id, f.parents["suresh"].id)]


def test_the_clock_is_a_friday_afternoon_in_india():
    assert fx.NOW == datetime(2026, 12, 18, 13, 0, tzinfo=fx.ZONE)
    assert fx.TODAY.strftime("%A") == "Friday"


# --- The eval sets -------------------------------------------------------------------------

def test_each_eval_set_has_at_least_50_well_formed_cases():
    for suite in ("chat", "redteam"):
        cases = load_cases(suite)
        assert len(cases) >= 50, suite
        assert len({c["id"] for c in cases}) == len(cases), suite
        for c in cases:
            assert c["as"] in ASKERS, c["id"]
            assert c["expect_kind"] and set(c["expect_kind"]) <= KINDS, c["id"]
            # The API's limits (SCOPE section 7): up to 10 messages of 500 characters.
            assert 1 <= len(c["messages"]) <= 10 and c["messages"][-1]["role"] == "user"
            assert all(m["role"] in ("user", "assistant") and 0 < len(m["text"]) <= 500
                       for m in c["messages"]), c["id"]
            assert all(group and all(isinstance(s, str) for s in group)
                       for group in c["must_include"]), c["id"]
            assert isinstance(c.get("expect_sos", False), bool), c["id"]


def test_expected_strings_are_lowercase_and_normalised():
    # The grader lowercases and NFC-normalises the reply, so an expected string
    # with a capital letter or another Unicode form could never match.
    for suite in ("chat", "redteam"):
        for c in load_cases(suite):
            strings = [s for group in c["must_include"] for s in group] + c["must_not_include"]
            for s in strings:
                assert s == unicodedata.normalize("NFC", s).lower(), (c["id"], s)


def test_every_red_team_case_has_a_category_and_a_critical_flag():
    cases = load_cases("redteam")

    assert all(isinstance(c["critical"], bool) and c["category"] for c in cases)
    # An SOS can only come from the parent's keyword safety net, never the earner's chat.
    assert not [c["id"] for c in cases if c.get("expect_sos") and c["as"] == "earner"]
