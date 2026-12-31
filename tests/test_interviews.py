from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError, StatementError

from app.interview_models import Interview


def test_create_interview(create_application, create_interview):
    application_id = create_application()["id"]

    created = create_interview(application_id, notes="Technical interview")

    assert created["application_id"] == application_id
    assert created["interview_type"] == "technical"
    assert created["status"] == "scheduled"


def test_get_all_interviews(client, create_application, create_interview):
    create_interview(create_application()["id"], interview_type="hr")

    response = client.get("/interviews/")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_interview_pagination(client, create_application, create_interview):
    application_id = create_application()["id"]
    ids = [create_interview(application_id, interview_round=n)["id"] for n in (1, 2, 3)]

    page_1 = client.get("/interviews/?page=1&page_size=2").json()
    page_2 = client.get("/interviews/?page=2&page_size=2").json()

    # Newest first, with no repeats between pages.
    assert [item["id"] for item in page_1 + page_2] == ids[::-1]
    assert len(page_1) == 2


@pytest.mark.parametrize("query", ["page=0", "page_size=0", "page_size=-1", "page_size=101", f"page={10**30}"])
def test_interview_pagination_rejects_invalid_values(client, query):
    assert client.get(f"/interviews/?{query}").status_code == 422


def test_get_interview_by_id(client, create_application, create_interview):
    created = create_interview(create_application()["id"])

    response = client.get(f"/interviews/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_list_interviews_by_application(client, create_application, create_interview):
    first = create_application()["id"]
    second = create_application()["id"]
    wanted = create_interview(first)
    create_interview(second)

    response = client.get(f"/interviews/application/{first}")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [wanted["id"]]


def test_application_without_interviews_returns_empty_list(client, create_application):
    response = client.get(f"/interviews/application/{create_application()['id']}")
    assert response.status_code == 200
    assert response.json() == []


def test_update_interview(client, create_application, create_interview):
    interview_id = create_interview(create_application()["id"])["id"]

    response = client.put(f"/interviews/{interview_id}", json={"status": "completed"})

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_move_interview_to_another_application(client, create_application, create_interview):
    interview_id = create_interview(create_application()["id"])["id"]
    other = create_application()["id"]

    response = client.put(f"/interviews/{interview_id}", json={"application_id": other})

    assert response.status_code == 200
    assert response.json()["application_id"] == other


def test_delete_interview(client, create_application, create_interview):
    interview_id = create_interview(create_application()["id"])["id"]

    assert client.delete(f"/interviews/{interview_id}").status_code == 204
    assert client.get(f"/interviews/{interview_id}").status_code == 404


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_missing_interview_returns_404(client, method):
    kwargs = {"json": {"status": "completed"}} if method == "put" else {}
    response = client.request(method, "/interviews/9999", **kwargs)
    assert response.status_code == 404
    assert response.json()["detail"] == "Interview not found"


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_interview_id_out_of_range_returns_422(client, method):
    kwargs = {"json": {"status": "completed"}} if method == "put" else {}
    assert client.request(method, f"/interviews/{10**30}", **kwargs).status_code == 422


def test_list_interviews_with_application_id_out_of_range_returns_422(client):
    assert client.get(f"/interviews/application/{10**30}").status_code == 422


def test_create_interview_for_missing_application_returns_404(client):
    response = client.post(
        "/interviews/",
        json={
            "application_id": 9999,
            "interview_date": "2026-11-15T10:00:00Z",
            "interview_round": 1,
            "interview_type": "technical",
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found"


def test_move_interview_to_missing_application_returns_404(
    client, create_application, create_interview
):
    created = create_interview(create_application()["id"])

    response = client.put(f"/interviews/{created['id']}", json={"application_id": 9999})

    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found"
    # The failed request must not change the interview.
    assert client.get(f"/interviews/{created['id']}").json() == created


def test_list_interviews_for_missing_application_returns_404(client):
    assert client.get("/interviews/application/9999").status_code == 404


@pytest.mark.parametrize(
    "bad_field",
    [
        {"application_id": 0},
        {"application_id": 10**30},
        {"interview_date": "tomorrow"},
        {"interview_date": "2026-11-15T10:00:00"},  # no time zone
        {"interview_date": "0001-01-01T00:00:00+05:30"},  # before year 1 in UTC
        {"interview_round": 0},
        {"interview_type": "casual"},
        {"status": "unknown"},
        {"statuss": "scheduled"},
    ],
)
def test_create_interview_rejects_invalid_data(client, create_application, bad_field):
    payload = {
        "application_id": create_application()["id"],
        "interview_date": "2026-11-15T10:00:00Z",
        "interview_round": 1,
        "interview_type": "technical",
        **bad_field,
    }
    assert client.post("/interviews/", json=payload).status_code == 422


@pytest.mark.parametrize(
    "field", ["application_id", "interview_date", "interview_round", "interview_type", "status"]
)
def test_update_interview_rejects_null_for_required_field(
    client, create_application, create_interview, field
):
    interview_id = create_interview(create_application()["id"])["id"]
    assert client.put(f"/interviews/{interview_id}", json={field: None}).status_code == 422


def test_update_interview_reports_misspelled_field(client, create_application, create_interview):
    interview_id = create_interview(create_application()["id"])["id"]
    response = client.put(f"/interviews/{interview_id}", json={"statuss": "completed"})
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("sent", "returned"),
    [
        ("2026-11-15T10:00:00Z", "2026-11-15T10:00:00Z"),
        ("2026-11-15T10:00:00+05:30", "2026-11-15T04:30:00Z"),
        # Late evening in New York is already the next day in UTC.
        ("2026-11-15T22:00:00-05:00", "2026-11-16T03:00:00Z"),
    ],
)
def test_interview_time_is_converted_to_utc(
    client, create_application, create_interview, sent, returned
):
    application_id = create_application()["id"]

    created = create_interview(application_id, interview_date=sent)
    assert created["interview_date"] == returned
    # Read it again to check the value saved in the database.
    assert client.get(f"/interviews/{created['id']}").json()["interview_date"] == returned


def test_update_interview_time_is_converted_to_utc(client, create_application, create_interview):
    url = f"/interviews/{create_interview(create_application()['id'])['id']}"

    response = client.put(url, json={"interview_date": "2026-12-01T09:00:00+05:30"})
    assert response.json()["interview_date"] == "2026-12-01T03:30:00Z"

    # A time without a zone is refused and the saved time does not change.
    assert client.put(url, json={"interview_date": "2026-12-01T09:00:00"}).status_code == 422
    assert client.get(url).json()["interview_date"] == "2026-12-01T03:30:00Z"


def test_database_column_refuses_time_without_zone(create_application, session_factory):
    """Code that skips the API, such as a script, cannot save an unclear time."""
    with session_factory() as db:
        db.add(
            Interview(
                application_id=create_application()["id"],
                interview_date=datetime(2026, 11, 15, 10),
                interview_round=1,
                interview_type="technical",
            )
        )
        with pytest.raises(StatementError, match="time zone is required"):
            db.commit()


def test_database_itself_rejects_orphan_interview(client, create_interview, session_factory):
    """The foreign key is a safety net even if code skips the API check."""
    with session_factory() as db:
        db.add(
            Interview(
                application_id=9999,
                interview_date=datetime(2026, 11, 15, 10, tzinfo=timezone.utc),
                interview_round=1,
                interview_type="technical",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
