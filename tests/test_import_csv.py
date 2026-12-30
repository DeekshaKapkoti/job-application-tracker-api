from pathlib import Path

import pytest

from app.models import Application
from scripts import import_applications_csv as importer

SEED_CSV = Path(__file__).resolve().parents[1] / "data" / "job_applications_seed.csv"
HEADER = "company_name,job_title,application_date,status,interview_round,notes,result\n"


@pytest.fixture(autouse=True)
def use_test_database(monkeypatch, session_factory):
    monkeypatch.setattr(importer, "SessionLocal", session_factory)


@pytest.fixture
def owner_id(add_user):
    return add_user("alice@example.com")


def test_import_reports_bad_rows_and_keeps_good_ones(tmp_path, session_factory, owner_id):
    csv_path = tmp_path / "applications.csv"
    csv_path.write_text(
        HEADER
        + "Good Co,Developer,2026-01-15, Offer ,2,,\n"
        + "Bad Status,Developer,2026-01-15,offered,2,,\n"
        + "Bad Date,Developer,15/01/2026,applied,0,,\n"
        + ",Developer,2026-01-15,applied,0,,\n",
        encoding="utf-8",
    )

    inserted, errors = importer.import_csv(csv_path, owner_id)

    assert inserted == 1
    # Line 1 is the header, so the bad rows are on lines 3, 4 and 5.
    assert [error.split(":")[0] for error in errors] == ["Line 3", "Line 4", "Line 5"]
    assert "status" in errors[0]
    with session_factory() as db:
        saved = db.query(Application).one()
        assert (saved.company_name, saved.status) == ("Good Co", "offer")
        assert (saved.notes, saved.result) == (None, "pending")
        assert saved.owner_id == owner_id


def test_seed_file_imports_completely(session_factory, owner_id):
    inserted, errors = importer.import_csv(SEED_CSV, owner_id)

    assert (inserted, errors) == (49, [])
    with session_factory() as db:
        assert db.query(Application).filter(Application.status == "offer").count() == 10


def test_import_for_unknown_user_saves_nothing(monkeypatch, session_factory):
    monkeypatch.setattr("sys.argv", ["import", "--email", "nobody@example.com"])
    with pytest.raises(SystemExit, match="No user with the email"):
        importer.main()
    with session_factory() as db:
        assert db.query(Application).count() == 0
