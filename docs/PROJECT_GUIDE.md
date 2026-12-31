# Project Guide

A beginner-friendly explanation of how the Interview Tracker API works inside. For installation, the full endpoint tables and credits, see the [README](../README.md).

## 1. What the project does

People looking for a job apply to many companies and lose track of them. This API stores each person's job applications and interviews, and keeps them private to that person.

It is a **backend only**: there is no website. Other programs send it requests and it answers with JSON. The `/docs` page (Swagger UI) lets you try every endpoint in a browser.

This project extends [innovationty/interview-tracker-api](https://github.com/innovationty/interview-tracker-api). The README lists which parts are original and which were added.

## 2. Words used in this guide

| Word | Meaning |
|---|---|
| API | A program that other programs talk to |
| Endpoint | One address and action, such as `POST /applications` |
| ORM | A tool (here SQLAlchemy) that lets Python classes represent database tables |
| Schema | A description of what valid input or output looks like |
| CRUD | Create, Read, Update, Delete |
| Hash | A one-way scramble. You can check a password against it, but not turn it back |
| Token (JWT) | A signed note that proves who you are until it expires |
| Foreign key | A column that points to a row in another table |

## 3. Features

- **Accounts:** register, log in and view your account
- **Applications:** create, list, view, update, delete, filter by status, search and view a summary
- **Interviews:** create, list, view, update and delete, each linked to an application
- **Privacy:** users can only reach their own records
- **Login protection:** repeated wrong passwords are blocked for up to 15 minutes
- **Time zones:** interview times must include a zone, and are stored and returned in UTC
- **CSV import:** a script loads 49 sample applications for a registered user

There are 18 endpoints: 3 for accounts, 8 for applications, 6 for interviews, and a public `/` that shows the API is running.

## 4. Architecture

The code is split into layers. Each layer has one job and passes work to the next.

```text
Client (Swagger UI, a website, a mobile app)
   |
   v
Routes          routers/auth.py, routers/applications.py, api_interviews.py
   |            Which address was called? Which status code goes back?
   |
   |--- Schemas        schemas.py        Is the input valid?
   |--- Login check    dependencies.py   Who is asking?
   v
Queries         user_crud.py, crud.py, interview_crud.py
   |            Read and change data, limited to the logged-in user
   v
Models          models.py, interview_models.py
   |            Python classes that match the database tables
   v
Database        database.py -> SQLite file job_tracker.db
```

**Why use layers?** Each part can be understood and changed by itself. For example, the ownership rule is in the query files, so a route cannot forget to filter by owner when it uses them.

### Example: `POST /interviews/`

1. FastAPI finds the matching function in `api_interviews.py`.
2. `get_current_user` reads the token, checks its signature and expiry, and loads the user. If that fails: **401**.
3. The `InterviewCreate` schema checks the body and converts the time to UTC. If that fails: **422**.
4. `require_application` checks that the application exists **and belongs to this user**. If not: **404**.
5. `interview_crud.create_interview` saves the row.
6. `InterviewResponse` decides which fields are returned, with **201**.

### Example: logging in

1. `login_limiter.py` records the attempt. If there are too many recent failures: **429**.
2. `user_crud.py` finds the user and checks the password against its Argon2 hash. If wrong: **401**, with the same message for an unknown email and a wrong password.
3. The failures counted for that email and network address are cleared.
4. `security.py` creates a token that is valid for 30 minutes.

The client then sends the token with every request: `Authorization: Bearer <token>`.

## 5. File structure

```text
interview-tracker-api/
|-- app/
|   |-- main.py               Creates the app, tables and error format
|   |-- config.py             Reads DATABASE_URL and SECRET_KEY
|   |-- database.py           Connection, sessions and the UTC column type
|   |-- models.py             users, login_attempts and applications tables
|   |-- interview_models.py   interviews table
|   |-- schemas.py            Input checks and response formats
|   |-- security.py           Password hashing and tokens
|   |-- dependencies.py       Finds the logged-in user
|   |-- login_limiter.py      Limits failed logins
|   |-- user_crud.py          User queries
|   |-- crud.py               Application queries
|   |-- interview_crud.py     Interview queries
|   |-- api_interviews.py     /interviews endpoints
|   |-- routers/
|       |-- auth.py           /auth endpoints
|       |-- applications.py   /applications endpoints
|-- tests/                    249 automated tests
|-- scripts/                  CSV import script
|-- data/                     Sample applications
|-- .github/workflows/        Runs the tests on GitHub
|-- .env.example              Template for your private .env file
|-- requirements.txt          Exact library versions
|-- Dockerfile, Procfile      Deployment files from the original project
```

**New to the code?** Read in this order: `main.py`, `models.py`, `schemas.py`, `routers/applications.py`, `crud.py`, then `dependencies.py` and `security.py`.

## 6. Database

```text
users                 applications              interviews
-----                 ------------              ----------
id  <---------------  owner_id
                      id  <-------------------  application_id

One user has many applications.
One application has many interviews.

login_attempts        (not linked to any other table)
```

| Table | Main columns |
|---|---|
| `users` | `id`, `email` (unique), `hashed_password`, `created_at` |
| `applications` | `id`, `owner_id`, `company_name`, `job_title`, `application_date`, `status`, `interview_round`, `notes`, `result`, `created_at`, `updated_at` |
| `interviews` | `id`, `application_id`, `interview_date`, `interview_round`, `interview_type`, `status`, `notes`, `created_at` |
| `login_attempts` | `id`, `account_key`, `address_key`, `created_at` |

Good to know:

- **Interviews have no owner column.** Their owner is found through the application, so the two can never disagree.
- **Deleting an application also deletes its interviews.** SQLAlchemy does this through `cascade="all, delete-orphan"`.
- **SQLite ignores foreign keys by default.** `database.py` turns them on for every connection.
- **`login_attempts` holds scrambled codes**, not real emails or network addresses.
- **`applications.interview_round` is separate from the `interviews` table.** Adding an interview does not change it.

## 7. Security choices

| Risk | What the project does |
|---|---|
| The database is stolen | Passwords are stored only as Argon2 hashes |
| Someone forges a token | Tokens are signed with a secret key, and the algorithm is fixed |
| The secret key leaks through Git | It is kept in `.env`, which Git ignores. The app does not start without a key of at least 32 characters |
| Someone tries another user's record ID | Queries are limited to the owner. The answer is 404, so it does not confirm that the record exists |
| Password guessing | 5 failures per email and address, or 20 per address, in 15 minutes |
| Passwords shown in error messages | The rejected input is removed from 422 responses |

## 8. Tests

```bash
python -m pytest -q
```

Each test gets its own empty in-memory database, so tests cannot affect each other or your real data. They cover normal use, invalid input, login, and two users trying to reach each other's records. The README lists the tests by file.

## 9. Known limitations

**Accounts**
- There is no logout, password reset or email confirmation. A token works until it expires.
- Registration is not rate limited, and its 409 answer reveals that an email is registered.
- The login limit counts per network address, so an attacker with many addresses gets more tries.

**Data**
- There are no database migrations. After changing a table, an existing database must be updated by hand or recreated.
- SQLite allows one write at a time, so it suits local use and small deployments.
- Filter, search and "interviews of one application" results are not split into pages.
- The summary loads all of a user's applications into memory. This is slow with very many records.
- Text may contain null characters. SQLite accepts them, but PostgreSQL would not.

**Deployment**
- The Docker image and the PythonAnywhere steps have not been tested with this version.
- The Docker container runs as the root user, and its database is lost with the container unless storage is attached.
- HTTPS must be set up on the server. Behind a proxy, the visitor's real address must be forwarded for login limits to work.

**License**
- The original repository had no license when checked on 30 December 2026. See the README before reusing the code.

## 10. Possible next steps

1. Add migrations with Alembic.
2. Move to PostgreSQL.
3. Add pages to filter and search results.
4. Limit registration, and add email confirmation and password reset.
5. Test the Docker image and run it as a normal user.
