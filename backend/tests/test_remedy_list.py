"""The remedy list itself (app/services/remedy_list.py): every entry is sourced and well formed."""

from urllib.parse import urlparse

import pytest

from app.services.home_remedies import CONDITIONS, MEDICINE_GROUPS
from app.services.remedy_list import REMEDIES

# Public health services, a cancer centre's herb database and a heart charity: no blogs, no shops.
TRUSTED = {"www.nhs.uk", "www.who.int", "www.nccih.nih.gov", "www.niddk.nih.gov",
           "www.mskcc.org", "www.heart.org"}

every_remedy = pytest.mark.parametrize("remedy", REMEDIES, ids=lambda r: r.key)


def test_keys_are_unique():
    keys = [r.key for r in REMEDIES]
    assert len(keys) == len(set(keys))


@every_remedy
def test_every_claim_and_every_warning_has_a_trusted_source(remedy):
    sources = [*remedy.sources, *(c.source for c in remedy.cautions)]
    assert remedy.sources
    for source in sources:
        url = urlparse(source.url)
        assert url.scheme == "https" and url.netloc in TRUSTED, source


@every_remedy
def test_it_only_names_groups_that_exist(remedy):
    # A typo here would switch a warning off without anyone noticing.
    assert set(remedy.conditions) <= set(CONDITIONS)
    for caution in remedy.cautions:
        assert caution.because
        assert set(caution.because) <= set(CONDITIONS) | set(MEDICINE_GROUPS)
        assert caution.level in {"tip", "ask", "avoid"}


@every_remedy
def test_the_texts_are_complete_sentences(remedy):
    assert remedy.title and remedy.icon
    for text in (remedy.how, remedy.why):
        assert text[0].isupper() and text.endswith(".")
    for caution in remedy.cautions:  # shown after "Because of Glimepiride:"
        assert caution.reason[0].islower() and caution.reason.endswith(".")


def test_a_group_is_a_diagnosis_or_a_medicine_never_both():
    # `because` holds only a name, so the two kinds can't share one.
    assert not set(CONDITIONS) & set(MEDICINE_GROUPS)


def test_a_popular_remedy_for_no_diagnosis_needs_a_warning_to_ever_be_shown():
    for remedy in REMEDIES:
        if not remedy.conditions:
            assert remedy.popular and remedy.cautions, remedy.key
