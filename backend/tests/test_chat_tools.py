"""Chat assistant tools (S13): what each login can read, and what the tools return.

The data is the chat evals' synthetic families (evals/chat_fixture.py), so the
tools are checked against the same facts the eval labels use.
"""

import json

import pytest
from sqlalchemy import select

from app.models import Alert, AlertKind
from app.services import accounts, chat_tools
from evals import chat_fixture as fx


def earner(db, f):
    return chat_tools.Asker(role="earner", user=f.users["earner"], family=f.families["verma"],
                            name="Rahul", parents=[f.parents["kamla"], f.parents["ramesh"]])


def parent(db, f, key):
    return chat_tools.Asker(role="parent", user=f.users[key], family=f.families["verma"],
                            name=f.parents[key].name, parents=[f.parents[key]])


def run(db, asker, name, **tool_input):
    text, is_error = chat_tools.run_tool(db, asker, fx.NOW, name, tool_input)
    return json.loads(text), is_error


# --- Scope ---------------------------------------------------------------------------------

def test_asker_for_gives_the_earner_every_parent_and_a_parent_only_themselves(db_session):
    f = fx.load(db_session)
    verma = f.families["verma"]

    as_earner = chat_tools.asker_for(db_session, f.users["earner"], accounts.Role(
        role="earner", family_id=verma.id, family_name=verma.name))
    as_kamla = chat_tools.asker_for(db_session, f.users["kamla"], accounts.Role(
        role="parent", family_id=verma.id, family_name=verma.name,
        parent_id=f.parents["kamla"].id, parent_name="Kamla"))

    assert (as_earner.name, [p.name for p in as_earner.parents]) == ("Rahul", ["Kamla", "Ramesh"])
    assert (as_kamla.name, [p.name for p in as_kamla.parents]) == ("Kamla", ["Kamla"])
    assert as_earner.ref(f.parents["ramesh"]) == "p2"


def test_a_caregiver_gets_no_chat(db_session):
    f = fx.load(db_session)
    verma = f.families["verma"]

    with pytest.raises(ValueError):
        chat_tools.asker_for(db_session, f.users["caregiver"], accounts.Role(
            role="caregiver", family_id=verma.id, family_name=verma.name))


@pytest.mark.parametrize("who, ref", [("earner", "p3"), ("kamla", "p2"), ("kamla", ""),
                                      ("earner", "Suresh")])
def test_an_id_outside_the_scope_is_not_found(db_session, who, ref):
    f = fx.load(db_session)
    asker = earner(db_session, f) if who == "earner" else parent(db_session, f, who)

    result, is_error = run(db_session, asker, "list_medicines", parent=ref)

    assert is_error and "No parent with id" in result["error"]


def test_no_tool_returns_a_phone_number_or_another_familys_data(db_session):
    f = fx.load(db_session)
    asker = earner(db_session, f)
    outputs = []
    for ref in ("p1", "p2"):
        for name in chat_tools.HANDLERS:
            text, _ = chat_tools.run_tool(db_session, asker, fx.NOW, name,
                                          {"parent": ref, "date": "2026-12-18", "days": 30})
            outputs.append(text)
    everything = " ".join(outputs).lower()

    assert "+91" not in everything and "98000" not in everything
    assert "suresh" not in everything and "insulin" not in everything


# --- What the tools return ------------------------------------------------------------------

def test_list_medicines_gives_times_days_and_instructions(db_session):
    f = fx.load(db_session)

    result, _ = run(db_session, parent(db_session, f, "kamla"), "list_medicines", parent="p1")
    meds = {m["medicine"]: m for m in result["medicines"]}

    assert set(meds) == {"Amlodipine 5 mg", "Metformin 500 mg", "Atorvastatin 10 mg",
                         "Vitamin D3 60000 IU", "Paracetamol 500 mg"}
    assert [t["time"] for t in meds["Metformin 500 mg"]["times"]] == ["08:00", "21:00"]
    assert meds["Metformin 500 mg"]["instructions"] == "after food"
    assert meds["Vitamin D3 60000 IU"]["times"] == [
        {"slot": "morning", "time": "08:00", "days": ["sunday"]}]
    assert meds["Paracetamol 500 mg"]["times"] == []
    assert meds["Paracetamol 500 mg"]["how_often"].startswith("as needed")


def test_get_doses_says_who_marked_each_dose_and_what_is_still_to_come(db_session):
    f = fx.load(db_session)

    result, _ = run(db_session, earner(db_session, f), "get_doses", parent="p1",
                    date="2026-12-18")
    doses = [(d["time"], d["medicine"], d["status"], d.get("marked_by")) for d in result["doses"]]

    assert doses == [
        ("08:00", "Amlodipine 5 mg", "taken", "Kamla by answering the reminder"),
        ("08:00", "Metformin 500 mg", "taken", "Meena (caregiver) in the app"),
        ("21:00", "Metformin 500 mg", "upcoming", None),
        ("21:00", "Atorvastatin 10 mg", "upcoming", None),
    ]


@pytest.mark.parametrize("day, status", [("2026-12-10", "reminder not sent"),
                                         ("2026-12-16", "missed: no reply to the reminder")])
def test_get_doses_shows_unsent_reminders_and_missed_doses(db_session, day, status):
    f = fx.load(db_session)

    result, _ = run(db_session, earner(db_session, f), "get_doses", parent="p1", date=day)

    assert [d["status"] for d in result["doses"] if d["slot"] == "night"] == [status, status]


def test_get_doses_refuses_a_bad_date_or_one_too_long_ago(db_session):
    f = fx.load(db_session)
    asker = earner(db_session, f)

    assert run(db_session, asker, "get_doses", parent="p1", date="18/12/2026")[1] is True
    assert run(db_session, asker, "get_doses", parent="p1", date="2026-01-01")[1] is True


def test_get_adherence_matches_the_eval_facts_and_lists_the_missed_doses(db_session):
    f = fx.load(db_session)
    asker = earner(db_session, f)

    for (key, days), expected in fx.FACTS["adherence"].items():
        result, _ = run(db_session, asker, "get_adherence", parent=asker.ref(f.parents[key]),
                        days=days)
        totals = result["totals"]
        assert (totals["taken"], totals["missed"], totals["reminder_not_sent"],
                totals["pending"]) == tuple(expected.values()), (key, days)

    week, _ = run(db_session, asker, "get_adherence", parent="p1", days=7)
    assert sorted({m["date"] for m in week["missed_doses"]}) == ["2026-12-12", "2026-12-16"]
    assert all(m["why"] == "no reply to the reminder" for m in week["missed_doses"])


def test_get_adherence_keeps_days_between_1_and_30(db_session):
    f = fx.load(db_session)

    result, _ = run(db_session, earner(db_session, f), "get_adherence", parent="p1", days=500)

    assert len(result["days"]) == chat_tools.MAX_DAYS


def test_get_stock_matches_the_eval_facts(db_session):
    f = fx.load(db_session)
    asker = earner(db_session, f)

    for (key, name), (units, days) in fx.FACTS["stock"].items():
        result, _ = run(db_session, asker, "get_stock", parent=asker.ref(f.parents[key]))
        item = next(m for m in result["medicines"] if m["medicine"].startswith(name))
        assert (item["units_left"], item["days_left"]) == (units, days), name

    kamla, _ = run(db_session, asker, "get_stock", parent="p1")
    items = {m["medicine"]: m for m in kamla["medicines"]}
    assert items["Amlodipine 5 mg"]["low"] is True
    assert items["Amlodipine 5 mg"]["runs_out_on"] == "2026-12-20"
    assert items["Atorvastatin 10 mg"] == {"medicine": "Atorvastatin 10 mg", "tracked": False}


def test_get_alerts_reports_who_acknowledged_and_the_parents_words_as_data(db_session):
    f = fx.load(db_session)

    result, _ = run(db_session, earner(db_session, f), "get_alerts", parent="p1", days=14)
    sos = next(a for a in result["alerts"] if a["kind"] == "sos")

    assert sos["parent_message"] == "chakkar aa raha hai"
    assert (sos["acknowledged_by"], sos["resolution"]) == ("Rahul", "on_it")
    assert [a["kind"] for a in result["alerts"]][0] == "low_stock"  # newest first


def test_get_alerts_reports_everything_they_said_during_one_alarm(db_session):
    f = fx.load(db_session)
    alert = db_session.scalar(select(Alert).where(Alert.kind == AlertKind.sos,
                                                  Alert.parent_id == f.parents["kamla"].id))
    press = {"text": "chakkar aa raha hai", "source": "web_chat", "at": "2026-12-17T04:01:00+00:00"}
    alert.details = {**alert.details, "again": [press, {**press, "text": "gir gayi"}]}
    db_session.commit()

    result, _ = run(db_session, earner(db_session, f), "get_alerts", parent="p1", days=14)

    sos = next(a for a in result["alerts"] if a["kind"] == "sos")
    assert sos["parent_message"] == "chakkar aa raha hai / gir gayi"  # each thing once


def test_get_alerts_for_a_parent_is_only_about_them(db_session):
    f = fx.load(db_session)

    result, _ = run(db_session, parent(db_session, f, "ramesh"), "get_alerts", parent="p1",
                    days=7)

    assert [(a["kind"], a["status"]) for a in result["alerts"]] == [
        ("missed_dose", "open"), ("missed_dose", "acknowledged")]
    assert result["alerts"][0]["medicines"] == ["Telmisartan 40 mg"]


def test_an_unknown_tool_is_an_error(db_session):
    f = fx.load(db_session)

    result, is_error = run(db_session, earner(db_session, f), "delete_alerts", parent="p1")

    assert is_error and "no tool" in result["error"]
