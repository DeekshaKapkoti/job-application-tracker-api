import pytest


def test_create_application_record(create_application):
    created = create_application()
    assert created["id"] > 0
    assert created["company_name"] == "TechNova"
    assert created["status"] == "applied"


def test_list_all_application_records(client, create_application):
    create_application(company_name="A Corp")
    create_application(company_name="B Corp", status="interviewing")

    response = client.get("/applications")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_list_applications_with_pagination(client, create_application):
    create_application(company_name="Company 1")
    create_application(company_name="Company 2")
    create_application(company_name="Company 3")

    # Request only two records on page 1.
    response = client.get("/applications?page=1&page_size=2")
    assert response.status_code == 200
    assert len(response.json()) == 2

    # Request the next page and expect the remaining one record.
    response_page_2 = client.get("/applications?page=2&page_size=2")
    assert response_page_2.status_code == 200
    assert len(response_page_2.json()) == 1


def test_get_single_application_record(client, create_application):
    app_id = create_application(job_title="Junior Backend Developer")["id"]

    response = client.get(f"/applications/{app_id}")
    assert response.status_code == 200
    assert response.json()["job_title"] == "Junior Backend Developer"


def test_update_application_record(client, create_application):
    app_id = create_application(status="interviewing", interview_round=2)["id"]

    updated = client.put(
        f"/applications/{app_id}",
        json={"status": "offer", "interview_round": 3, "result": "Offer received"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "offer"
    assert updated.json()["interview_round"] == 3
    # Fields that were not sent stay the same.
    assert updated.json()["company_name"] == "TechNova"


def test_delete_application_record(client, create_application):
    app_id = create_application()["id"]

    deleted = client.delete(f"/applications/{app_id}")
    assert deleted.status_code == 204
    assert client.get(f"/applications/{app_id}").status_code == 404


def test_filter_by_status(client, create_application):
    create_application(company_name="DataWorks", status="applied")
    create_application(company_name="CloudEdge", status="interviewing")

    filtered = client.get("/applications/filter?status=interviewing")
    assert filtered.status_code == 200
    data = filtered.json()
    assert len(data) == 1
    assert data[0]["company_name"] == "CloudEdge"


def test_search_by_company_name_or_job_title(client, create_application):
    create_application(company_name="CloudEdge", job_title="Backend Engineer")
    create_application(company_name="OtherCo", job_title="Data Analyst")

    by_company = client.get("/applications/search?keyword=cloud")
    assert by_company.status_code == 200
    assert [item["company_name"] for item in by_company.json()] == ["CloudEdge"]

    by_title = client.get("/applications/search?keyword=analyst")
    assert [item["company_name"] for item in by_title.json()] == ["OtherCo"]


@pytest.mark.parametrize("keyword", ["%", "_"])
def test_search_treats_sql_wildcards_as_plain_text(client, create_application, keyword):
    create_application(company_name="Plain Corp")
    create_application(company_name=f"Odd{keyword}Name")

    response = client.get("/applications/search", params={"keyword": keyword})
    assert [item["company_name"] for item in response.json()] == [f"Odd{keyword}Name"]


def test_search_rejects_blank_keyword(client):
    response = client.get("/applications/search", params={"keyword": "   "})
    assert response.status_code == 400


def test_summary_endpoint(client, create_application):
    create_application(company_name="DataWorks", status="applied", interview_round=0)
    create_application(status="interviewing", interview_round=2, result=None)
    create_application(status="offer", interview_round=3, result="Offer accepted")

    summary = client.get("/applications/summary")
    assert summary.status_code == 200
    assert summary.json() == {
        "total_applications": 3,
        "status_breakdown": {"applied": 1, "interviewing": 1, "offer": 1},
        # A missing result counts as pending.
        "result_breakdown": {"pending": 2, "Offer accepted": 1},
        "average_interview_round": 1.67,
    }


def test_summary_with_no_applications(client):
    assert client.get("/applications/summary").json() == {
        "total_applications": 0,
        "status_breakdown": {},
        "result_breakdown": {},
        "average_interview_round": 0.0,
    }


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_missing_application_record_returns_404(client, method):
    kwargs = {"json": {"status": "offer"}} if method == "put" else {}
    response = client.request(method, "/applications/9999", **kwargs)
    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found"


@pytest.mark.parametrize("method", ["get", "put", "delete"])
@pytest.mark.parametrize("bad_id", [0, 2_147_483_648, 10**30])
def test_application_id_out_of_range_returns_422(client, method, bad_id):
    kwargs = {"json": {"status": "offer"}} if method == "put" else {}
    assert client.request(method, f"/applications/{bad_id}", **kwargs).status_code == 422


def test_largest_allowed_application_id_returns_404(client):
    assert client.get("/applications/2147483647").status_code == 404


def test_page_number_limits(client):
    assert client.get("/applications?page=2147483647&page_size=100").json() == []
    assert client.get(f"/applications?page={10**30}").status_code == 422


@pytest.mark.parametrize(
    "bad_field",
    [
        {"company_name": ""},
        {"company_name": "   "},
        {"job_title": "   "},
        {"application_date": "not-a-date"},
        {"status": "offered"},
        {"interview_round": -1},
        {"statuss": "applied"},
    ],
)
def test_create_application_rejects_invalid_data(client, bad_field):
    payload = {
        "company_name": "TechNova",
        "job_title": "Backend Developer",
        "application_date": "2026-04-10",
        **bad_field,
    }
    assert client.post("/applications", json=payload).status_code == 422


def test_create_application_trims_whitespace(create_application):
    created = create_application(company_name="  TechNova  ", job_title=" Developer ")
    assert created["company_name"] == "TechNova"
    assert created["job_title"] == "Developer"


@pytest.mark.parametrize(
    "field", ["company_name", "job_title", "application_date", "status", "interview_round"]
)
def test_update_application_rejects_null_for_required_field(client, create_application, field):
    app_id = create_application()["id"]
    assert client.put(f"/applications/{app_id}", json={field: None}).status_code == 422


def test_update_application_reports_misspelled_field(client, create_application):
    app_id = create_application()["id"]

    response = client.put(f"/applications/{app_id}", json={"statuss": "offer"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "statuss"]


def test_update_application_allows_clearing_notes(client, create_application):
    app_id = create_application(notes="Old note")["id"]

    response = client.put(f"/applications/{app_id}", json={"notes": None})
    assert response.status_code == 200
    assert response.json()["notes"] is None


def test_deleting_application_deletes_only_its_interviews(
    client, create_application, create_interview
):
    doomed = create_application()["id"]
    kept = create_application()["id"]
    create_interview(doomed)
    kept_interview = create_interview(kept)

    assert client.delete(f"/applications/{doomed}").status_code == 204
    assert [item["id"] for item in client.get("/interviews/").json()] == [kept_interview["id"]]
