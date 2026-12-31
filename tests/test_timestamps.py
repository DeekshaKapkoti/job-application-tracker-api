from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text


def assert_is_current_utc_time(value):
    assert value.endswith("Z")
    age = datetime.now(timezone.utc) - datetime.fromisoformat(value)
    # The database stores whole seconds here, so allow a little difference.
    assert timedelta(seconds=-2) < age < timedelta(seconds=60)


def test_application_timestamps_are_labelled_as_utc(client, create_application):
    created = create_application()
    assert_is_current_utc_time(created["created_at"])
    assert_is_current_utc_time(created["updated_at"])
    # Reading the record again gives the same text.
    assert client.get(f"/applications/{created['id']}").json() == created


def test_interview_created_at_is_labelled_as_utc(create_application, create_interview):
    interview = create_interview(create_application()["id"])
    assert_is_current_utc_time(interview["created_at"])


@pytest.mark.parametrize("path", ["/applications", "/applications/search?keyword=TechNova"])
def test_lists_also_label_timestamps(client, create_application, path):
    create_application()
    item = client.get(path).json()[0]
    assert_is_current_utc_time(item["created_at"])
    assert_is_current_utc_time(item["updated_at"])


def test_update_changes_updated_at_but_not_created_at(
    client, create_application, session_factory
):
    url = f"/applications/{create_application()['id']}"
    with session_factory() as db:
        # Written the way existing databases store it: UTC without a label.
        db.execute(
            text(
                "UPDATE applications SET created_at = '2026-01-02 03:04:05', "
                "updated_at = '2026-01-02 03:04:05'"
            )
        )
        db.commit()

    before = client.get(url).json()
    assert before["created_at"] == before["updated_at"] == "2026-01-02T03:04:05Z"

    after = client.put(url, json={"status": "offer"}).json()
    assert after["created_at"] == "2026-01-02T03:04:05Z"
    assert_is_current_utc_time(after["updated_at"])
