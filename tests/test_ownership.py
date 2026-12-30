"""Two users share one database here: Bob must never see or change Alice's data."""

from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.models import Application
from app.security import ALGORITHM, SECRET_KEY

APPLICATION_ENDPOINTS = sorted(
    (method, route.path)
    for route in app.routes
    if route.path.startswith("/applications")
    for method in route.methods
)
NEW_APPLICATION = {
    "company_name": "BobCo",
    "job_title": "Tester",
    "application_date": "2026-05-01",
}


@pytest.fixture
def alice(client):
    return client


@pytest.fixture
def bob(log_in):
    return log_in("bob@example.com")


@pytest.fixture
def alices(alice, create_application):
    """An application that belongs to Alice."""
    return create_application(company_name="AliceCo", job_title="Secret Role", status="offer")


# --- Login is required ---


def test_all_application_endpoints_are_checked_below():
    assert len(APPLICATION_ENDPOINTS) == 8


@pytest.mark.parametrize(("method", "path"), APPLICATION_ENDPOINTS)
def test_every_application_endpoint_requires_login(anonymous_client, method, path):
    """Reads the endpoints from the app, so a new unprotected one fails this test."""
    response = anonymous_client.request(method, path.replace("{application_id}", "1"))
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_expired_token_cannot_reach_applications(anonymous_client, add_user):
    issued_at = datetime.now(timezone.utc) - timedelta(minutes=31)
    claims = {
        "sub": str(add_user("alice@example.com")),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=30),
    }
    token = jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)
    response = anonymous_client.get(
        "/applications", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


# --- Bob cannot reach Alice's application ---


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_other_users_application_looks_like_it_does_not_exist(bob, alices, method):
    kwargs = {"json": {"company_name": "Hacked"}} if method == "put" else {}
    real = bob.request(method, f"/applications/{alices['id']}", **kwargs)
    missing = bob.request(method, "/applications/9999", **kwargs)

    assert real.status_code == missing.status_code == 404
    # The same answer, so Bob cannot find out which IDs are in use.
    assert real.json() == missing.json()


def test_failed_update_and_delete_leave_the_application_unchanged(alice, bob, alices):
    url = f"/applications/{alices['id']}"
    bob.put(url, json={"company_name": "Hacked", "notes": None})
    bob.delete(url)

    response = alice.get(url)
    assert response.status_code == 200
    assert response.json() == alices


@pytest.mark.parametrize(
    "path",
    [
        "/applications",
        "/applications/filter?status=offer",
        "/applications/search?keyword=AliceCo",
        "/applications/search?keyword=Secret",
    ],
)
def test_lists_filters_and_searches_show_only_own_records(alice, bob, alices, path):
    assert [item["id"] for item in alice.get(path).json()] == [alices["id"]]
    assert bob.get(path).json() == []


def test_search_matching_both_users_returns_only_own_records(alice, bob, alices):
    """Guards against the "company OR title" condition escaping the owner check."""
    bobs = bob.post("/applications", json={**NEW_APPLICATION, "job_title": "Secret Role"}).json()

    for keyword in ("Co", "Secret"):
        found = bob.get("/applications/search", params={"keyword": keyword}).json()
        assert [item["id"] for item in found] == [bobs["id"]]
        found = alice.get("/applications/search", params={"keyword": keyword}).json()
        assert [item["id"] for item in found] == [alices["id"]]


def test_summary_counts_only_own_records(alice, bob, alices):
    assert bob.get("/applications/summary").json() == {
        "total_applications": 0,
        "status_breakdown": {},
        "result_breakdown": {},
        "average_interview_round": 0.0,
    }

    bob.post("/applications", json={**NEW_APPLICATION, "interview_round": 4})
    assert bob.get("/applications/summary").json()["average_interview_round"] == 4.0
    assert bob.get("/applications/summary").json()["status_breakdown"] == {"applied": 1}
    assert alice.get("/applications/summary").json()["status_breakdown"] == {"offer": 1}


def test_pages_are_filled_with_own_records_only(alice, bob):
    """If paging ran before the owner check, pages would have gaps."""
    own = []
    for _ in range(3):
        alice.post("/applications", json=NEW_APPLICATION)
        own.append(bob.post("/applications", json=NEW_APPLICATION).json()["id"])

    page_1 = bob.get("/applications?page=1&page_size=2").json()
    page_2 = bob.get("/applications?page=2&page_size=2").json()
    assert [item["id"] for item in page_1] == [own[2], own[1]]
    assert [item["id"] for item in page_2] == [own[0]]


# --- Ownership comes from the token ---


def test_new_application_belongs_to_the_logged_in_user(alice, bob, session_factory):
    created = bob.post("/applications", json=NEW_APPLICATION)
    assert created.status_code == 201

    url = f"/applications/{created.json()['id']}"
    assert bob.get(url).status_code == 200
    assert alice.get(url).status_code == 404
    with session_factory() as db:
        owner_id = db.query(Application).one().owner_id
    assert owner_id == bob.get("/auth/me").json()["id"]


def test_owner_cannot_be_chosen_or_changed_in_a_request(alice, alices, bob):
    bob_id = bob.get("/auth/me").json()["id"]

    created = alice.post("/applications", json={**NEW_APPLICATION, "owner_id": bob_id})
    updated = alice.put(f"/applications/{alices['id']}", json={"owner_id": bob_id})

    assert created.status_code == updated.status_code == 422
    assert bob.get("/applications").json() == []


@pytest.mark.parametrize("owner_id", [None, 9999])
def test_database_refuses_an_application_without_a_real_owner(session_factory, owner_id):
    with session_factory() as db:
        db.add(
            Application(
                company_name="NoOwner",
                job_title="Tester",
                application_date=date(2026, 5, 1),
                owner_id=owner_id,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
