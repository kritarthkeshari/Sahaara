"""The home remedy rules (app/services/home_remedies.py): the right diagnosis, the right warning."""

import pytest

from app.services import home_remedies as home
from app.services.prescription_check import in_family
from app.services.remedy_list import REMEDIES

BY_KEY = {r.key: r for r in REMEDIES}


def check(key, conditions=(), medicines=(), allergies=()):
    return home.check(BY_KEY[key], list(conditions), list(medicines), list(allergies))


def shown(conditions=(), medicines=(), allergies=()):
    report = home.report(list(conditions), list(medicines), list(allergies))
    return {s.remedy.key: s.status for s in report.suggestions}


# --- Which diagnosis is it? -----------------------------------------------------

@pytest.mark.parametrize(("typed", "groups"), [
    ("Type 2 diabetes", ["diabetes"]),
    ("Sugar", ["diabetes"]),
    ("Diabetes and high BP", ["diabetes", "bp"]),
    ("BP", ["bp"]),
    ("Hypertension (stage 1)", ["bp"]),
    ("High cholesterol", ["cholesterol"]),
    ("GERD", ["acidity"]),
    ("Osteoarthritis, right knee", ["joints"]),
    ("Iron-deficiency anaemia", ["anaemia"]),
    ("Hypothyroidism", ["thyroid"]),
    ("CKD stage 3", ["kidney"]),
])
def test_the_usual_ways_to_write_a_diagnosis_are_understood(typed, groups):
    assert home.conditions_in(typed) == groups


@pytest.mark.parametrize("typed", [
    "BPH",  # an enlarged prostate, not BP
    "Low BP", "BP low", "Low sugar",  # the advice would be the wrong way round
    "Pulmonary hypertension", "Type 1 diabetes", "Diabetes insipidus",
    "Rheumatoid arthritis", "Gout", "Sickle cell anaemia", "Kidney stones", "Thyroid cancer",
    "Asthma",
])
def test_a_different_illness_with_a_similar_name_gets_no_remedies(typed):
    assert home.conditions_in(typed) == []


def test_an_overactive_thyroid_is_not_the_kind_treated_with_thyroid_tablets():
    assert home.conditions_in("Overactive thyroid") == ["overactive thyroid"]
    assert home.conditions_in("Hyperthyroidism") == ["overactive thyroid"]


# --- Which medicine is it? ------------------------------------------------------

@pytest.mark.parametrize(("name", "groups"), [
    ("Metformin 500", {"diabetes medicines"}),
    ("Tab. Glycomet-GP 1", {"diabetes medicines"}),
    ("Sitagliptin + Metformin", {"diabetes medicines"}),
    ("Empagliflozin", {"diabetes medicines"}),
    ("Glimepiride", {"diabetes medicines", "medicines that can drop sugar"}),
    ("Gliclazide MR", {"diabetes medicines", "medicines that can drop sugar"}),
    ("Insulin glargine", {"diabetes medicines", "insulin", "medicines that can drop sugar"}),
    ("Lantus", {"diabetes medicines", "insulin", "medicines that can drop sugar"}),
    ("Ecosprin 75", {"blood thinners"}),
    ("Clopidogrel", {"blood thinners"}),
    ("Rivaroxaban", {"blood thinners"}),
    ("Enoxaparin", {"blood thinners"}),
    ("Warfarin", {"blood thinners", "warfarin"}),
    ("Acitrom", {"blood thinners", "warfarin"}),
    ("Thyronorm 50 mcg", {"thyroid tablets"}),
    ("Levothyroxine", {"thyroid tablets"}),
    ("Amlodipine", {"blood pressure medicines"}),
    ("Metoprolol", {"blood pressure medicines"}),
    ("Hydrochlorothiazide", {"blood pressure medicines"}),
    ("Telmisartan + Amlodipine", {"blood pressure medicines", "medicines that raise potassium"}),
    ("Ramipril", {"blood pressure medicines", "medicines that raise potassium"}),
    ("Codeine", {"strong painkillers"}),
    ("Omeprazole", set()),
    ("Atorvastatin", set()),
    ("Paracetamol", set()),
    ("Glycerin suppository", set()),  # starts like a diabetes medicine, isn't one
    ("Vitamin D3", set()),
])
def test_medicines_land_in_the_right_groups(name, groups):
    assert {g for g, family in home.MEDICINE_GROUPS.items() if in_family(name, family)} == groups


# --- What speaks against a remedy? ------------------------------------------------

def test_a_diabetes_medicine_turns_karela_and_methi_into_ask_the_doctor():
    for key in ("karela", "methi"):
        result = check(key, ["Type 2 diabetes"], ["Glimepiride", "Omeprazole"])
        assert result.status == "ask"
        assert [n.because for n in result.notes] == ["Glimepiride"]
        assert "blood sugar" in result.notes[0].reason


def test_a_popular_remedy_is_never_called_good():
    everything = ["Diabetes", "High BP", "High cholesterol", "Joint pain", "Cough"]
    for remedy in REMEDIES:
        if remedy.popular:
            assert home.check(remedy, everything, [], []).status != "good"
            assert home.check(remedy, [], [], []).status == "weak"


def test_mulethi_is_flagged_for_high_bp_even_when_nobody_has_a_cough():
    assert shown(["High blood pressure"])["mulethi"] == "avoid"
    assert "mulethi" not in shown(["High cholesterol"])  # no cough and no risk: not shown
    # The tablet alone is enough: the family may not have recorded the diagnosis.
    assert shown([], ["Amlodipine"])["mulethi"] == "avoid"


def test_a_diagnosis_and_its_tablet_are_one_reason_not_two():
    result = check("mulethi", ["High BP"], ["Amlodipine"])
    assert [n.because for n in result.notes] == ["High BP"]


def test_two_medicines_of_a_kind_are_named_together():
    result = check("karela", ["Diabetes"], ["Metformin", "Glimepiride"])
    assert [n.because for n in result.notes] == ["Metformin and Glimepiride"]


@pytest.mark.parametrize(("key", "conditions", "medicines", "status"), [
    ("isabgol", ["Constipation"], [], "good"),
    ("isabgol", ["Constipation", "Difficulty swallowing"], [], "avoid"),
    ("isabgol", ["Constipation"], ["Thyronorm"], "ask"),
    ("isabgol", ["Constipation"], ["Insulin glargine"], "ask"),
    ("isabgol", ["Constipation"], ["Metformin"], "good"),  # only insulin matters here
    ("garlic", ["High cholesterol"], ["Ecosprin"], "ask"),
    ("greens", ["Anaemia"], ["Warfarin"], "ask"),
    ("greens", ["Anaemia"], ["Ecosprin"], "good"),  # vitamin K matters for warfarin only
    ("packs", ["Knee pain"], [], "good"),
    ("packs", ["Knee pain", "Sugar"], [], "ask"),  # a burn on a numb foot goes unnoticed
    ("packs", ["Knee pain"], ["Metformin"], "ask"),
    ("lemon_honey", ["Cough", "Diabetes"], [], "ask"),
    ("water", ["Constipation", "Heart failure"], [], "ask"),
    ("early_dinner", ["Acidity"], ["Metformin"], "good"),
    ("early_dinner", ["Acidity"], ["Glimepiride"], "ask"),  # a long gap can drop blood sugar
    ("walk", ["High BP"], [], "good"),
    ("walk", ["High BP", "Osteoarthritis"], [], "ask"),
    ("low_sodium_salt", ["High BP"], [], "ask"),  # needs a yes for everyone
    ("low_sodium_salt", ["High BP", "CKD"], [], "avoid"),
    ("ashwagandha", ["Thyroid"], [], "avoid"),
    ("ashwagandha", [], ["Amlodipine"], "ask"),
])
def test_the_status_follows_the_records(key, conditions, medicines, status):
    assert check(key, conditions, medicines).status == status


def test_a_tip_is_shown_but_the_remedy_stays_good():
    for key, word in (("walk", "carry"), ("fruit", "juice")):
        result = check(key, ["Type 2 diabetes"], ["Glimepiride"])
        assert (result.status, result.notes[0].because) == ("good", "Glimepiride")
        assert word in result.notes[0].reason
    assert check("walk", ["Type 2 diabetes"], ["Metformin"]).notes == []


def test_the_strictest_warning_wins_and_every_reason_is_kept():
    result = check("karela", ["Diabetes", "Kidney disease"], ["Metformin"])
    assert result.status == "avoid"
    assert [n.level for n in result.notes] == ["ask", "avoid"]


def test_kidney_disease_puts_every_food_change_on_hold():
    conditions = ["Diabetes", "High cholesterol", "Constipation", "Anaemia", "Kidney disease"]
    for key in ("grains", "fruit", "nuts", "fibre", "greens"):
        assert check(key, conditions).status == "ask"


def test_a_recorded_allergy_rules_a_remedy_out():
    result = check("nuts", ["High cholesterol"], allergies=["Peanuts", "Penicillin"])
    assert (result.status, result.notes[0].because) == ("avoid", "Peanuts")
    assert result.notes[0].source is None  # the family's own record, not a web page


# --- The whole report -------------------------------------------------------------

def test_the_synthetic_demo_parent_sees_good_ones_first_then_the_warnings():
    report = home.report(["Type 2 diabetes", "High blood pressure", "High cholesterol"],
                         ["Glimepiride", "Omeprazole"], ["Penicillin"])

    statuses = [s.status for s in report.suggestions]
    assert statuses == sorted(statuses, key=home.ORDER.index)
    # One walk helps all three, so it comes first.
    assert report.suggestions[0].remedy.key == "walk"
    assert len(report.suggestions[0].helps) == 3
    assert {s.remedy.key: s.status for s in report.suggestions if s.status != "good"} == {
        "mulethi": "avoid", "karela": "ask", "methi": "ask", "ashwagandha": "ask",
        "low_sodium_salt": "ask", "garlic": "weak"}
    assert [d.condition for d in report.see_doctor] == ["Type 2 diabetes", "High blood pressure"]
    assert report.no_remedies_for == []
    assert report.medicines_without_rules == ["Omeprazole"]


def test_what_the_list_does_not_know_is_said_out_loud():
    report = home.report(["Asthma", "Kidney disease"], ["Salbutamol"], [])
    assert report.no_remedies_for == ["Asthma", "Kidney disease"]
    assert [d.condition for d in report.see_doctor] == ["Kidney disease"]
    assert report.medicines_without_rules == ["Salbutamol"]


def test_nothing_recorded_suggests_nothing():
    report = home.report([], [], [])
    assert report.suggestions == report.see_doctor == report.no_remedies_for == []
