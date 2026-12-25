"""Only one worker does a job at a time (worker/lock.py)."""

import pytest

from worker.lock import only_one


def test_a_second_worker_has_to_leave_it():
    with only_one("reminders") as first, only_one("reminders") as second:
        assert (first, second) == (True, False)


def test_the_lock_is_free_again_afterwards():
    for _ in range(2):
        with only_one("reminders") as mine:
            assert mine


def test_the_lock_is_free_again_after_an_error():
    with pytest.raises(RuntimeError), only_one("reminders"):
        raise RuntimeError("the round failed")

    with only_one("reminders") as mine:
        assert mine


def test_leaving_empty_handed_does_not_free_the_other_workers_lock():
    with only_one("reminders") as first:
        with only_one("reminders") as second:
            assert not second
        with only_one("reminders") as third:
            assert first and not third


def test_other_jobs_are_not_held_up():
    # Reading a photo can take longer than a minute. Reminders go on meanwhile.
    with only_one("photos") as photos, only_one("reminders") as reminders:
        assert photos and reminders
