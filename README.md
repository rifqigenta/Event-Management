# Event Management API

A RESTful API (plus a small server-rendered web UI) for managing technical conferences:
events, tracks, speakers, sessions, and attendee registrations.

Built with Django, Django REST Framework, PostgreSQL, and JWT authentication.

## Features

- **Events:** CRUD, venue, dates, description, capacity, search / filter / ordering, pagination.
- **Tracks:** CRUD, each track belongs to one event; names are unique per event.
- **Speakers:** CRUD (staff only to write), linked to sessions.
- **Sessions:** scheduled inside an event with a track, a speaker, and a time slot.
  Overlapping sessions are rejected within the same track, and a speaker cannot be in two sessions at once.
- **Registrations:** attendees register themselves. Duplicate registrations and registrations beyond capacity are rejected.
  Cancelling a registration frees the seat.
- **Auth and permissions:** JWT (access + refresh), every endpoint requires login, owner/staff rules on writes.
- **API docs:** OpenAPI schema, Swagger UI, and ReDoc (drf-spectacular).
- **Web UI (bonus):** Django Templates + TailwindCSS (CDN) with session login, event list/detail, forms, registration.
- **Extras:** rate limiting, console logging, API versioning (`/api/v1/`), Docker setup, 115 automated tests.

## Tech stack

| Area                 | Choice                                                           |
| -------------------- | ---------------------------------------------------------------- |
| Language / framework | Python 3.10+ (3.11 in Docker), Django 5.2, Django REST Framework |
| Database             | PostgreSQL 15                                                    |
| Auth                 | JWT via `djangorestframework-simplejwt`                          |
| Docs                 | `drf-spectacular` (+ `drf-spectacular-sidecar`)                  |
| Frontend             | Django Templates, TailwindCSS (CDN)                              |
| Server               | gunicorn + whitenoise                                            |
| Tests                | Django `TestCase`, DRF `APIClient`                               |
| Infra                | Docker, docker-compose                                           |

## Project structure

```
event-management/
├── config/            # Django project (settings, urls, wsgi)
├── events/            # Single app: models, API, web views, tests
│   ├── models.py
│   ├── serializers.py
│   ├── permissions.py
│   ├── services.py    # Registration business logic (shared by API and web)
│   ├── views.py       # API viewsets
│   ├── urls.py        # API routes
│   ├── web_views.py   # Template views
│   ├── web_urls.py
│   ├── forms.py
│   └── tests/
├── templates/
├── static/
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Setup (local)

Requirements: Python 3.10+, PostgreSQL 15+, Git.

```bash
git clone https://github.com/<your-username>/event-management.git
cd event-management

python -m venv venv
# Windows PowerShell: venv\Scripts\Activate.ps1
# macOS / Linux:      source venv/bin/activate

pip install -r requirements.txt
```

Create the database and user in PostgreSQL:

```sql
CREATE USER event_user WITH PASSWORD 'your_password';
ALTER USER event_user CREATEDB;   -- needed so Django can create a test database
CREATE DATABASE event_db OWNER event_user;
```

Create your `.env` from the example and fill in the values:

```bash
cp .env.example .env
```

Generate a secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

Run migrations, create an admin, and start the server:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Web UI: http://127.0.0.1:8000/
- Swagger UI: http://127.0.0.1:8000/api/docs/
- Django Admin: http://127.0.0.1:8000/admin/

## Environment variables

| Variable        | Description           | Example               |
| --------------- | --------------------- | --------------------- |
| `SECRET_KEY`    | Django secret key     | `...`                 |
| `DEBUG`         | Debug mode            | `True`                |
| `ALLOWED_HOSTS` | Comma-separated hosts | `localhost,127.0.0.1` |
| `DB_NAME`       | Database name         | `event_db`            |
| `DB_USER`       | Database user         | `event_user`          |
| `DB_PASSWORD`   | Database password     | `change-me`           |
| `DB_HOST`       | Database host         | `localhost`           |
| `DB_PORT`       | Database port         | `5432`                |

`.env` is git-ignored. Only `.env.example` is committed.

## Run with Docker

```bash
cp .env.example .env
docker compose up --build
```

In another terminal, create an admin (the Docker database starts empty):

```bash
docker compose exec web python manage.py createsuperuser
```

The app is served at http://127.0.0.1:8000/. Migrations run automatically on start.
`DB_HOST` is overridden to `db` by docker-compose.
Use `docker compose down -v` to also remove the database volume.

## Running tests

```bash
python manage.py test events
```

115 tests cover models and constraints, authentication, permissions, the Event/Track/Speaker/Session/Registration APIs,
schedule conflicts, capacity, duplicate registrations, rate limiting, API docs, and the web UI.
The database user needs the `CREATEDB` privilege (Django creates and drops `test_<DB_NAME>`).

Inside Docker: `docker compose exec web python manage.py test events`.

## API documentation

- Swagger UI: `/api/docs/`
- ReDoc: `/api/redoc/`
- OpenAPI schema: `/api/schema/`

To authenticate in Swagger: call `POST /api/v1/auth/token/`, click **Authorize**, and paste the `access` token (without `Bearer`).

### Authentication

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_password"}'
```

Use the returned `access` token as `Authorization: Bearer <access>`.
Access tokens last 30 minutes; refresh tokens last 1 day.

### Endpoints (base path `/api/v1/`)

| Method                  | Path                   | Description                                    | Access                                               |
| ----------------------- | ---------------------- | ---------------------------------------------- | ---------------------------------------------------- |
| POST                    | `/auth/token/`         | Obtain access and refresh tokens               | Anyone                                               |
| POST                    | `/auth/token/refresh/` | Refresh the access token                       | Anyone                                               |
| GET                     | `/auth/me/`            | Current user                                   | Logged in                                            |
| GET, POST               | `/events/`             | List / create events                           | Logged in (creator becomes owner)                    |
| GET, PUT, PATCH, DELETE | `/events/{id}/`        | Event detail / update / delete                 | Read: logged in. Write: owner or staff               |
| GET, POST               | `/tracks/`             | List / create tracks                           | Read: logged in. Create: owner of the event or staff |
| GET, PUT, PATCH, DELETE | `/tracks/{id}/`        | Track detail / update / delete                 | Write: owner of the event or staff                   |
| GET, POST               | `/speakers/`           | List / create speakers                         | Read: logged in. Write: staff                        |
| GET, PUT, PATCH, DELETE | `/speakers/{id}/`      | Speaker detail / update / delete               | Write: staff                                         |
| GET, POST               | `/sessions/`           | List / create sessions                         | Read: logged in. Create: owner of the event or staff |
| GET, PUT, PATCH, DELETE | `/sessions/{id}/`      | Session detail / update / delete               | Write: owner of the event or staff                   |
| GET, POST               | `/registrations/`      | List own registrations (staff: all) / register | Logged in                                            |
| GET, DELETE             | `/registrations/{id}/` | Registration detail / cancel                   | Owner or staff                                       |

List endpoints are paginated (10 per page, `?page=N`) and return `{count, next, previous, results}`.

**Query parameters**

| Resource      | Parameters                                                                                                                                              |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Events        | `search`, `ordering` (`start_date`, `title`, `capacity`, `created_at`, prefix `-` to reverse), `venue__icontains`, `start_date__gte`, `start_date__lte` |
| Tracks        | `event`, `search`, `ordering`                                                                                                                           |
| Speakers      | `search`, `ordering`                                                                                                                                    |
| Sessions      | `event`, `track`, `speaker`, `search`, `ordering`                                                                                                       |
| Registrations | `event`, `attendee`, `ordering`                                                                                                                         |

**Status codes**

| Code            | Meaning                                                                                  |
| --------------- | ---------------------------------------------------------------------------------------- |
| 200 / 201 / 204 | Success / created / deleted                                                              |
| 400             | Validation error (invalid dates, schedule conflict, duplicate or full registration, ...) |
| 401             | Missing or invalid token                                                                 |
| 403             | Authenticated but not allowed (not the event owner or staff)                             |
| 404             | Not found (also used for other users' registrations, so their existence is not leaked)   |
| 405             | Method not allowed (registrations cannot be edited)                                      |
| 409             | Cannot delete a track or speaker that is still used by a session                         |
| 429             | Rate limit exceeded                                                                      |

**Example: create a session**

```json
POST /api/v1/sessions/
{
  "event": 1,
  "track": 1,
  "speaker": 1,
  "title": "Intro Django",
  "description": "",
  "start_time": "2026-12-10T10:00:00+07:00",
  "end_time": "2026-12-10T11:00:00+07:00"
}
```

### Web UI routes

| Path                                                            | Description                                                     |
| --------------------------------------------------------------- | --------------------------------------------------------------- |
| `/accounts/login/`                                              | Login (session-based)                                           |
| `/`                                                             | Event list with search and pagination                           |
| `/events/<id>/`                                                 | Event detail with tracks, sessions, speakers, register / cancel |
| `/events/create/`, `/events/<id>/edit/`, `/events/<id>/delete/` | Event forms (owner or staff)                                    |
| `/events/<id>/tracks/new/`, `/events/<id>/sessions/new/`        | Add track / session                                             |
| `/sessions/<id>/edit/`, `/sessions/<id>/delete/`                | Edit / delete a session                                         |

## Database design

```mermaid
erDiagram
    USER ||--o{ EVENT : "created_by"
    USER ||--o{ REGISTRATION : "attendee"
    EVENT ||--o{ TRACK : has
    EVENT ||--o{ SESSION : has
    EVENT ||--o{ REGISTRATION : has
    TRACK ||--o{ SESSION : groups
    SPEAKER ||--o{ SESSION : presents
```

| Model        | Notable constraints                                                            |
| ------------ | ------------------------------------------------------------------------------ |
| Event        | `end_date > start_date` (check), `capacity >= 1` (check)                       |
| Track        | unique `(event, name)`; deleted with its event                                 |
| Speaker      | unique, nullable `email`                                                       |
| Session      | `end_time > start_time` (check); `track` is `RESTRICT`, `speaker` is `PROTECT` |
| Registration | unique `(event, attendee)`                                                     |

## Assumptions and design decisions

- **Attendee = Django `User`.** No separate attendee model. Users are created through the Django Admin (there is no public sign-up, as it was not requested).
- **Permissions.** Any logged-in user can create an event and becomes its owner. Only the owner or staff can edit/delete an event and manage its tracks and sessions. Speakers are global and managed by staff only. All API endpoints require JWT.
- **Schedule conflicts.** Two sessions conflict when their time ranges overlap in the same track. Back-to-back sessions (10:00 end, 10:00 start) are allowed. A speaker also cannot be in two overlapping sessions (an addition beyond the brief). Sessions must fall inside the event's time range, and a track must belong to the session's event.
- **Capacity and duplicates.** The registration logic lives in `events/services.py` and is shared by the API and the web UI. It runs in `transaction.atomic()` and locks the event row with `select_for_update()` so simultaneous requests cannot oversubscribe the last seat. A database unique constraint is the final safety net against duplicates.
- **Capacity changes.** Capacity cannot be lowered below the number of existing registrations.
- **Deletion rules.** Deleting an event cascades to its tracks, sessions, and registrations. A track or speaker still used by a session cannot be deleted (API returns 409).
- **Time zones.** Stored in UTC, displayed in `Asia/Jakarta` (`USE_TZ = True`).
- **Business rules are validated on the server** (serializers, model `clean()`, database constraints), never only in the frontend.
-
