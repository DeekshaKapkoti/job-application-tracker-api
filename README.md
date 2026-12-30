# Job Application and Interview Preparation Tracker API

> **Attribution:** This project extends [innovationty/interview-tracker-api](https://github.com/innovationty/interview-tracker-api), which is the work of its original author. The interviews feature and the improvements listed under [Credits and Contributions](#credits-and-contributions) were added by Deeksha Kapkoti.

## Project Overview

This project is a backend-only REST API. The original version was built by its author for university coursework. It helps users track job applications, interview stages, notes, and outcomes in a simple and structured way.

The API is designed to be:

- easy to understand for students
- suitable for Swagger UI demonstration
- suitable for a technical report and oral presentation

## Credits and Contributions

### Original work

By [innovationty](https://github.com/innovationty) (commit author name `sc22tw`), April 2026, commits `14454fa` to `35da408`:

- The FastAPI project structure, database setup and `applications` table
- All `/applications` endpoints: create, read, update, delete, pagination, filter, search and summary
- The seed dataset, the CSV import script and the first application tests
- The Dockerfile, Procfile, `PYTHONANYWHERE_DEPLOYMENT.md` and `TECHNICAL_REPORT.md`
- Most of this README

### Added in this version

By Deeksha Kapkoti, November to December 2026, all commits after `35da408`:

| Area | Contribution | Files |
|---|---|---|
| Interviews | New `interviews` table linked to applications, with full create, read, update and delete endpoints | `app/api_interviews.py`, `app/interview_crud.py`, `app/interview_models.py` (new) |
| Time zones | Interview times must include a time zone and are stored in UTC | `app/database.py`, `app/schemas.py` |
| Validation | `null` in required fields, unknown fields, blank names and out-of-range IDs return 422 instead of crashing or being ignored | `app/schemas.py`, `app/routers/applications.py` |
| Data integrity | Foreign keys are enforced, and deleting an application deletes its interviews | `app/database.py`, `app/models.py` |
| Search | `%` and `_` are treated as plain text | `app/crud.py` |
| CSV import | Rows are checked with the API's rules, and invalid rows are reported instead of changed | `scripts/import_applications_csv.py` |
| Tests | Grew from 10 to 90, using an in-memory database | `tests/` |

These additions were developed with AI assistance (Claude Code).

To see exactly what was added:

```bash
git diff 35da408 HEAD
```

### License

The original repository had no license when checked on 30 December 2026, so its author keeps all rights to the original code. This repository does not grant permission to reuse that code. Please contact the original author about reuse.

## Coursework Purpose

This system demonstrates core web service concepts required in a typical university module:

- API design with clear endpoints
- SQL database integration
- data validation and serialization
- CRUD operations
- structured testing with pytest

## Main Features

- Create a job application record
- List all application records
- Retrieve one application by ID
- Update an existing application
- Delete an application
- Filter records by status
- Search records by company name or job title
- View summary metrics for application progress
- Create, list, view, update and delete interviews linked to an application
- Store interview times in UTC, whatever time zone they are sent in

## Technology Stack

- FastAPI: web framework and automatic API documentation
- SQLite: lightweight relational database for local development
- SQLAlchemy ORM: model and database interaction layer
- Pydantic: request validation and response schemas
- Uvicorn: ASGI server for running FastAPI
- pytest + TestClient: automated endpoint tests

## Why FastAPI

FastAPI was chosen because it is well suited for coursework projects:

- clear, modern Python syntax
- built-in request validation with Pydantic
- automatic Swagger UI generation
- easy mapping between models, schemas, and endpoints

This makes the project straightforward to explain in an oral exam.

## Why SQLite

SQLite was chosen for simplicity and portability:

- no separate database server is required
- easy setup for local testing and marking
- fully compatible with SQLAlchemy ORM

It is ideal for a student backend API where the focus is API design and data handling.

## Data Source and Licensing

This coursework project uses a small seed CSV file for local demonstration:

- data/job_applications_seed.csv

The seed file is educational sample data for testing the API flow. For assessed submissions that require public datasets, the same import workflow can be used with a dataset from:

- Kaggle: https://www.kaggle.com/datasets
- data.gov.uk: https://www.data.gov.uk/
- Google Dataset Search: https://datasetsearch.research.google.com/

Always verify dataset license terms and cite the dataset source in your technical report.

## AI-Assisted Dataset Workflow

Generative AI can support a simple workflow:

1. Identify a relevant public dataset.
2. Inspect columns and clean fields.
3. Map columns to the Application model fields.
4. Use the import script to load rows into SQLite.
5. Validate imported results via Swagger UI and tests.

## Project Structure

```text
webcwk1/
|-- app/
|   |-- __init__.py
|   |-- main.py
|   |-- database.py
|   |-- models.py
|   |-- schemas.py
|   |-- crud.py
|   |-- api_interviews.py
|   |-- interview_crud.py
|   |-- interview_models.py
|   |-- routers/
|       |-- __init__.py
|       |-- applications.py
|-- tests/
|   |-- __init__.py
|   |-- conftest.py
|   |-- test_applications.py
|   |-- test_import_csv.py
|   |-- test_interviews.py
|-- data/
|   |-- job_applications_seed.csv
|-- scripts/
|   |-- import_applications_csv.py
|-- requirements.txt
|-- README.md
```

## Installation

1. Clone the repository and open the project folder.
2. Create and activate a virtual environment.
3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env`, then set `SECRET_KEY` to the output of:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The app does not start without a `SECRET_KEY` of at least 32 characters. It signs the login tokens, so keep `.env` private. On a server, set it as an environment variable instead.

## Run Locally

Run the API server:

```bash
uvicorn app.main:app --reload
```
Default local URL:

- http://127.0.0.1:8000

## Swagger UI

Open interactive API documentation at:

- http://127.0.0.1:8000/docs

Alternative OpenAPI JSON:

- http://127.0.0.1:8000/openapi.json

## Accounts and Login

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register` | Create an account with an email and a password of 12 to 128 characters |
| POST | `/auth/login` | Get an access token that is valid for 30 minutes (form fields `username`, which is the email, and `password`) |
| GET | `/auth/me` | View the logged-in account |

Every `/applications` and `/interviews` endpoint requires the token in an `Authorization: Bearer <token>` header. Users can only reach their own records. Another user's record returns 404, the same as one that does not exist.

An interview belongs to the owner of its application. It can only be created in, or moved to, an application of the same user.

In Swagger UI, use the **Authorize** button and enter the email as the username.

## Interview Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/interviews/` | Create an interview for an existing application |
| GET | `/interviews/?page=1&page_size=20` | List interviews, newest first (`page_size` is 1 to 100) |
| GET | `/interviews/{interview_id}` | Get one interview |
| GET | `/interviews/application/{application_id}` | List the interviews of one application |
| PUT | `/interviews/{interview_id}` | Update only the fields that are sent |
| DELETE | `/interviews/{interview_id}` | Delete an interview |

Deleting an application also deletes its interviews.

Example request body for `POST /interviews/`:

```json
{
  "application_id": 1,
  "interview_date": "2026-11-15T10:00:00+05:30",
  "interview_round": 1,
  "interview_type": "technical"
}
```

- `interview_type`: `technical`, `hr` or `managerial`
- `status`: `scheduled` (default), `completed` or `cancelled`

### Interview Times and Time Zones

`interview_date` must include a time zone. It is stored and returned in UTC.

| Sent | Result |
|---|---|
| `2026-11-15T10:00:00+05:30` | Accepted, returned as `2026-11-15T04:30:00Z` |
| `2026-11-15T10:00:00Z` | Accepted, returned unchanged (`Z` means UTC) |
| `2026-11-15T10:00:00` | Refused with 422, because the time zone is unknown |

Clients should convert the returned time to the user's local time for display. The original offset is not kept.

`created_at` and `updated_at` are also in UTC when using SQLite, but are returned without the `Z`.

## Error Responses

| Code | Meaning |
|---|---|
| 400 | The search keyword is blank |
| 401 | The login details are wrong, or the token is missing, invalid or expired |
| 404 | The application or interview does not exist, or it belongs to another user |
| 409 | The email is already registered |
| 422 | The request is invalid: for example a wrong value, an unknown field name, `null` in a required field, or an ID outside 1 to 2147483647 |

## Running Tests

```bash
python -m pytest tests -q
```

The tests use an in-memory database and never open `job_tracker.db`.

## Deployment

The current PythonAnywhere deployment flow is documented in [PYTHONANYWHERE_DEPLOYMENT.md](PYTHONANYWHERE_DEPLOYMENT.md). It uses the experimental `pa website create` ASGI command that matches the live deployment setup.

## Import Seed Data

The repository includes a professional seed dataset with **49 job application records** from leading technology companies (Google, Microsoft, Amazon, Apple, Netflix, Tesla, IBM, Oracle, Spotify, and others).

Register a user first, then run the CSV import script with that user's email. The imported applications will belong to them:

```bash
python scripts/import_applications_csv.py --email you@example.com
```

Output:
```
Imported 49 records from data\job_applications_seed.csv
```

**Dataset Coverage:**
- **49 job applications** from top global tech companies
- **Status distribution**: 8 applied, 18 interviewing, 10 offers, 8 rejected, 5 withdrawn
- **Interview progression**: Records with 0-4 interview rounds
- **Realistic scenarios**: Phone screens, coding assessments, system design rounds, offers, and rejections

The import script uses the AI-assisted workflow pattern:
1. **Source identification**: Professional dataset covering major tech companies
2. **Format inspection**: CSV with company_name, job_title, application_date, status, interview_round, notes, result
3. **Schema mapping**: Python script maps CSV columns to Application ORM model fields
4. **Batch import**: Database transaction handles all 49 records. Each row is checked with the same rules as the API, and invalid rows are skipped and reported with their line number
5. **Outcome verification**: SQL query confirms all records persisted successfully

## API Documentation

Primary API documentation is available in two formats:

- Live Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

For coursework submission, export the API docs to PDF and place the file in this repository.
Recommended filename:

- `API_DOCUMENTATION.pdf`

Then add its repository link in your technical report submission section.

## Submission Checklist (Coursework 1)

- Public GitHub repository with visible commit history
- Runnable source code matching the presented version
- README with setup, run, and docs links
- API documentation file (PDF) referenced from README/report
- Technical report with GenAI declaration
- Presentation slides for oral exam
- Optional deployment URL and demonstration evidence
