# Job Application and Interview Preparation Tracker API

> **Attribution:** This project extends [innovationty/interview-tracker-api](https://github.com/innovationty/interview-tracker-api), which is the work of its original author. User accounts, private data, the interviews feature and the improvements listed under [Credits and Contributions](#credits-and-contributions) were added by Deeksha Kapkoti.

## Project Overview

This project is a backend-only REST API. The original version was built by its author for university coursework. It helps users track job applications, interview stages, notes, and outcomes in a simple and structured way. Each user logs in and can only reach their own data.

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
| Accounts and login | Registration, Argon2 password hashing and 30-minute JWT access tokens | `app/routers/auth.py`, `app/security.py`, `app/dependencies.py`, `app/user_crud.py`, `app/config.py` (new) |
| Login rate limiting | Repeated failed logins are blocked for up to 15 minutes | `app/login_limiter.py` (new) |
| Private data | Every application has an owner, and interviews are private through their application | `app/crud.py`, `app/interview_crud.py`, `app/models.py` |
| Interviews | New `interviews` table linked to applications, with full create, read, update and delete endpoints | `app/api_interviews.py`, `app/interview_crud.py`, `app/interview_models.py` (new) |
| Time zones | Interview times must include a time zone. All times are stored and returned in UTC | `app/database.py`, `app/schemas.py` |
| Validation | `null` in required fields, unknown fields, blank names and out-of-range IDs return 422 instead of crashing or being ignored | `app/schemas.py`, `app/routers/applications.py` |
| Data integrity | Foreign keys are enforced, and deleting an application deletes its interviews | `app/database.py`, `app/models.py` |
| Search | `%` and `_` are treated as plain text | `app/crud.py` |
| CSV import | Rows are checked with the API's rules, and invalid rows are reported instead of changed | `scripts/import_applications_csv.py` |
| Tests and CI | Grew from 10 to 249 tests, run by GitHub Actions on pushes and pull requests | `tests/`, `.github/workflows/tests.yml` |

These additions were developed with AI assistance (Claude Code).

To see exactly what was added:

```bash
git diff 35da408 HEAD
```

### License

The original repository had no license when checked on 30 December 2026, so its author keeps all rights to the original code. This repository does not grant permission to reuse that code. Please contact the original author about reuse.

## Main Features

- Register, log in and view your account
- Limit repeated failed logins
- Keep each user's applications and interviews private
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
- PyJWT: signed login tokens
- pwdlib with Argon2: password hashing
- pytest + TestClient: automated endpoint tests
- GitHub Actions: runs the tests automatically

## Why FastAPI

The original author chose FastAPI for:

- clear, modern Python syntax
- built-in request validation with Pydantic
- automatic Swagger UI generation
- easy mapping between models, schemas, and endpoints

## Why SQLite

SQLite was chosen for simplicity and portability:

- no separate database server is required
- easy setup for local testing
- fully compatible with SQLAlchemy ORM

It is ideal for a student backend API where the focus is API design and data handling.

## Data Source and Licensing

This project uses a small seed CSV file for local demonstration:

- data/job_applications_seed.csv

The seed file is educational sample data for testing the API flow. The same import workflow can be used with a public dataset from:

- Kaggle: https://www.kaggle.com/datasets
- data.gov.uk: https://www.data.gov.uk/
- Google Dataset Search: https://datasetsearch.research.google.com/

Always verify dataset license terms and cite the dataset source.

## AI-Assisted Dataset Workflow

Generative AI can support a simple workflow:

1. Identify a relevant public dataset.
2. Inspect columns and clean fields.
3. Map columns to the Application model fields.
4. Use the import script to load rows into SQLite.
5. Validate imported results via Swagger UI and tests.

## Project Structure

```text
interview-tracker-api/
|-- .github/workflows/tests.yml    Runs the tests on GitHub
|-- app/
|   |-- main.py                    Creates the app and connects the routes
|   |-- config.py                  Reads settings from the environment
|   |-- database.py                Database connection and UTC column type
|   |-- models.py                  users, login attempts and applications tables
|   |-- interview_models.py        interviews table
|   |-- schemas.py                 Input checks and response formats
|   |-- security.py                Password hashing and tokens
|   |-- dependencies.py            Finds the logged-in user
|   |-- login_limiter.py           Limits failed logins
|   |-- user_crud.py               User queries
|   |-- crud.py                    Application queries
|   |-- interview_crud.py          Interview queries
|   |-- api_interviews.py          /interviews endpoints
|   |-- routers/
|       |-- auth.py                /auth endpoints
|       |-- applications.py        /applications endpoints
|-- data/job_applications_seed.csv
|-- scripts/import_applications_csv.py
|-- tests/
|-- .env.example                   Template for your private .env file
|-- Dockerfile
|-- requirements.txt
```

## Installation

Python 3.12 is recommended. It is the version used by the tests and the Docker image.

1. Clone the repository and open the project folder.
2. Create and activate a virtual environment.

   Windows PowerShell:

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   macOS or Linux:

   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Copy `.env.example` to a new file named `.env`.
5. Create a secret key, then paste it after `SECRET_KEY=` in `.env`:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

The app does not start without a `SECRET_KEY` of at least 32 characters. It signs the login tokens, so keep `.env` private. On a server, set it as an environment variable instead.

## Run Locally

Run the API server:

```bash
python -m uvicorn app.main:app --reload
```

The app creates `job_tracker.db` on the first start. A database made before user accounts were added does not have the `owner_id` column and cannot be used: rename it and let the app create a new one.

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

### Login Limits

Failed logins are counted over a moving 15-minute window:

- 5 failures for the same email from the same network address
- 20 failures from the same network address for any emails

After that, login returns 429 with a `Retry-After` header giving the seconds to wait. A successful login clears the count for that email and address. Only scrambled codes are stored, not the emails or addresses.

Behind a reverse proxy, configure the server to trust the proxy's forwarded address (for example Uvicorn's `--forwarded-allow-ips`). Otherwise all visitors appear to share one address and one limit.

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

`created_at` and `updated_at` are also returned in UTC, for example `2026-12-30T13:07:04Z`.

## Error Responses

| Code | Meaning |
|---|---|
| 400 | The search keyword is blank |
| 401 | The login details are wrong, or the token is missing, invalid or expired |
| 404 | The application or interview does not exist, or it belongs to another user |
| 409 | The email is already registered |
| 422 | The request is invalid: for example a wrong value, an unknown field name, `null` in a required field, or an ID outside 1 to 2147483647 |
| 429 | Too many failed logins. Wait for the time in the `Retry-After` header |

## Running Tests

```bash
python -m pytest -q
```

There are 249 tests. They use an in-memory database and never open `job_tracker.db`. GitHub Actions also runs them with Python 3.12 on every push and pull request.

| File | Tests | Covers |
|---|---|---|
| `test_applications.py` | 43 | Application endpoints |
| `test_interviews.py` | 45 | Interview endpoints and time zones |
| `test_ownership.py` | 43 | Login required, and two users kept apart |
| `test_login.py` | 39 | Login, tokens and the secret key |
| `test_auth.py` | 37 | Registration |
| `test_login_limiter.py` | 19 | Login rate limiting |
| `test_security.py` | 9 | Password hashing |
| `test_timestamps.py` | 5 | UTC timestamps |
| `test_users.py` | 4 | Users table |
| `test_import_csv.py` | 3 | CSV import |
| `test_database.py` | 2 | Creating tables when several servers start together |

## Deployment

The original author's PythonAnywhere steps are in [PYTHONANYWHERE_DEPLOYMENT.md](PYTHONANYWHERE_DEPLOYMENT.md). They have not been tested with this version, and the `polowu.pythonanywhere.com` address in them belongs to the original deployment.

Any deployment of this version must set `SECRET_KEY` as an environment variable and use HTTPS, because passwords and tokens are sent with requests.

## Known Limitations

- Login attempts are limited, but registration is not.
- There is no logout, password reset or email confirmation. A token works until it expires.
- Filter and search results are not paginated.
- SQLite suits local use and small deployments. There are no database migrations yet.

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
