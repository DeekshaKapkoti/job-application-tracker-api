"""Two users share one database here: Bob must never see or change Alice's data."""

from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from fastapi.routing import iter_route_contexts
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.models import Application
from app.security import ALGORITHM, SECRET_KEY

# Everything else must require login. Add a path here only on purpose.
PUBLIC_PATHS = {
    "/",
    "/auth/register",
    "/auth/login",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
}
PROTECTED_ENDPOINTS = sorted(
    (method, route.path)
    # Lists every route, including any that are hidden from the docs.
    for route in iter_route_contexts(app.routes)
    if route.path not in PUBLIC_PATHS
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


def test_all_private_endpoints_are_checked_below():
    # 8 for applications, 6 for interviews and /auth/me.
    assert len(PROTECTED_ENDPOINTS) == 15


@pytest.mark.parametrize(("method", "path"), PROTECTED_ENDPOINTS)
def test_every_private_endpoint_requires_login(anonymous_client, method, path):
    """Reads the endpoints from the app, so a new unprotected one fails this test."""
    url = path.replace("{application_id}", "1").replace("{interview_id}", "1")
    response = anonymous_client.request(method, url)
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


# --- Bob cannot reach Alice's interview ---


@pytest.fixture
def alices_interview(alices, create_interview):
    return create_interview(alices["id"], notes="Private notes")


@pytest.fixture
def bobs_application(bob):
    return bob.post("/applications", json=NEW_APPLICATION).json()


def new_interview(application_id):
    return {
        "application_id": application_id,
        "interview_date": "2026-11-15T10:00:00Z",
        "interview_round": 1,
        "interview_type": "hr",
    }


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_other_users_interview_looks_like_it_does_not_exist(bob, alices_interview, method):
    kwargs = {"json": {"status": "cancelled"}} if method == "put" else {}
    real = bob.request(method, f"/interviews/{alices_interview['id']}", **kwargs)
    missing = bob.request(method, "/interviews/9999", **kwargs)

    assert real.status_code == missing.status_code == 404
    assert real.json() == missing.json() == {"detail": "Interview not found"}


def test_failed_update_and_delete_leave_the_interview_unchanged(alice, bob, alices_interview):
    url = f"/interviews/{alices_interview['id']}"
    bob.put(url, json={"status": "cancelled", "notes": None})
    bob.delete(url)
    assert alice.get(url).json() == alices_interview


def test_interview_list_shows_only_own_records(alice, bob, alices_interview, bobs_application):
    assert bob.get("/interviews/").json() == []

    bobs = bob.post("/interviews/", json=new_interview(bobs_application["id"])).json()
    assert [item["id"] for item in bob.get("/interviews/").json()] == [bobs["id"]]
    assert [item["id"] for item in alice.get("/interviews/").json()] == [alices_interview["id"]]


def test_interview_pages_are_filled_with_own_records_only(
    alice, bob, alices, bobs_application
):
    own = []
    for _ in range(3):
        alice.post("/interviews/", json=new_interview(alices["id"]))
        created = bob.post("/interviews/", json=new_interview(bobs_application["id"]))
        own.append(created.json()["id"])

    page_1 = bob.get("/interviews/?page=1&page_size=2").json()
    page_2 = bob.get("/interviews/?page=2&page_size=2").json()
    assert [item["id"] for item in page_1 + page_2] == own[::-1]
    assert len(page_1) == 2


def test_cannot_list_interviews_of_another_users_application(alice, bob, alices_interview):
    path = f"/interviews/application/{alices_interview['application_id']}"
    assert [item["id"] for item in alice.get(path).json()] == [alices_interview["id"]]

    response = bob.get(path)
    assert response.status_code == 404
    assert response.json() == bob.get("/interviews/application/9999").json()


def test_cannot_add_an_interview_to_another_users_application(alice, bob, alices):
    real = bob.post("/interviews/", json=new_interview(alices["id"]))
    missing = bob.post("/interviews/", json=new_interview(9999))

    assert real.status_code == missing.status_code == 404
    assert real.json() == missing.json() == {"detail": "Application not found"}
    assert alice.get("/interviews/").json() == []


def test_cannot_move_own_interview_into_another_users_application(
    alice, bob, alices, bobs_application
):
    bobs = bob.post("/interviews/", json=new_interview(bobs_application["id"])).json()

    response = bob.put(f"/interviews/{bobs['id']}", json={"application_id": alices["id"]})

    assert response.status_code == 404
    assert bob.get(f"/interviews/{bobs['id']}").json() == bobs
    assert alice.get("/interviews/").json() == []


def test_cannot_take_another_users_interview(alice, bob, alices_interview, bobs_application):
    url = f"/interviews/{alices_interview['id']}"

    response = bob.put(url, json={"application_id": bobs_application["id"]})

    assert response.status_code == 404
    assert bob.get("/interviews/").json() == []
    assert alice.get(url).json() == alices_interview


def test_deleting_own_application_keeps_other_users_interviews(
    alice, bob, alices_interview, bobs_application
):
    bob.post("/interviews/", json=new_interview(bobs_application["id"]))
    assert bob.delete(f"/applications/{bobs_application['id']}").status_code == 204
    assert alice.get("/interviews/").json() == [alices_interview]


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
