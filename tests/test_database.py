import pytest
from sqlalchemy.exc import OperationalError

from app import database


@pytest.fixture
def create_all_fails(monkeypatch):
    """Make creating tables fail a number of times. Returns the list of calls."""
    monkeypatch.setattr(database.time, "sleep", lambda _seconds: None)

    def _setup(times):
        calls = []

        def fake_create_all(bind):
            calls.append(bind)
            if len(calls) <= times:
                raise OperationalError("CREATE TABLE users", {}, Exception("already exists"))

        monkeypatch.setattr(database.Base.metadata, "create_all", fake_create_all)
        return calls

    return _setup


def test_create_tables_tries_again_if_another_process_was_first(create_all_fails):
    calls = create_all_fails(times=2)
    database.create_tables()
    assert len(calls) == 3


def test_create_tables_reports_an_error_that_does_not_go_away(create_all_fails):
    calls = create_all_fails(times=100)
    with pytest.raises(OperationalError):
        database.create_tables(attempts=4)
    assert len(calls) == 4
