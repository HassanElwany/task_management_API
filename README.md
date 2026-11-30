# Task Management API

Task Management API is a Django REST service for personal task lists. An authenticated user can create, retrieve, update, delete, and complete their own tasks. Every task has a title, an optional description, a due date, a priority, and a status.

The service stores tasks in SQLite and issues JSON Web Tokens for API clients. It is maintained by Hassan Elwany, a Python automation and API developer in Riyadh.

## Features

- Create, list, retrieve, update, and delete tasks.
- Each list contains only the tasks owned by the authenticated user.
- Priorities are `Low`, `Medium`, and `High`. Statuses are `Pending` and `Completed`.
- Mark a pending task completed. The API records the completion time.
- Setting `status` to `Completed` or `Pending` on create or update keeps `completed_at` in step with that status.
- JWT access tokens, refresh tokens, and refresh-token blacklist.
- Django admin at `/admin/`, with task filters for status and priority.
- After an admin login, the Django REST framework browsable API is available at `/api/tasks/`.

Accounts are created with `createsuperuser` or the admin. Login uses the username.

## Tech stack

- Python 3.12
- Django 5.1
- Django REST Framework 3.15
- djangorestframework-simplejwt 5.3
- SQLite
- WhiteNoise for static files and Gunicorn for the production process
- python-dotenv for local environment files

## Quick start

```bash
git clone https://github.com/HassanElwany/task_management_API.git
cd task_management_API
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

On Windows, activate the environment with `.venv\Scripts\activate`.

`createsuperuser` asks for a username, an email address, and a password. The password validators require at least eight characters, reject common passwords, and reject all-numeric passwords. A non-interactive example:

```bash
DJANGO_SUPERUSER_USERNAME=hassan \
DJANGO_SUPERUSER_EMAIL=hassan@example.com \
DJANGO_SUPERUSER_PASSWORD='replace-with-a-strong-password' \
python manage.py createsuperuser --noinput
```

The API listens on `http://127.0.0.1:8000/`. Paths end with a slash.

An editable install from a checkout is also supported:

```bash
pip install -e .
```

`requirements.txt` is the pinned install used by CI.

### Docker

The image runs migrations on startup, then serves the API with Gunicorn. Pass a secret at runtime. The SQLite database lives inside the container and is removed when the container is removed.

```bash
docker build -t task-management-api .
docker run --name task-api -p 8000:8000 \
  -e DJANGO_SECRET_KEY='replace-with-a-long-random-string' \
  -e DJANGO_DEBUG=False \
  -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
  task-management-api
```

In another terminal:

```bash
docker exec \
  -e DJANGO_SUPERUSER_USERNAME=hassan \
  -e DJANGO_SUPERUSER_EMAIL=hassan@example.com \
  -e DJANGO_SUPERUSER_PASSWORD='replace-with-a-strong-password' \
  task-api python manage.py createsuperuser --noinput
```

## Configuration

Copy `.env.example` to `.env`. The process reads that file from the project root. Variables already set in the environment take precedence.

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes, when debug is off | Dev fallback only when debug is on, or while tests run | Signs sessions and JWTs |
| `DJANGO_DEBUG` | No | `False` | `1`, `true`, `yes`, or `on` enables debug mode. Any other non-empty value turns it off |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | Comma-separated hostnames accepted by Django |

Generate a secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Set a unique `DJANGO_SECRET_KEY` and `DJANGO_DEBUG=False` before exposing the service. If debug is off and the secret is missing, the process stops with an error.

Access tokens last 60 minutes. Refresh tokens last 1 day. Both lifetimes are set in `SIMPLE_JWT` in `task_management_API/settings.py`.

The database file is `db.sqlite3` in the project root. It is gitignored.

## API

Send `Authorization: Bearer <access-token>` on task requests. A Django session cookie also works, which is how the browsable API authenticates after `/admin/` login.

### Endpoints

| Method | Path | Auth | Success | Purpose |
| --- | --- | --- | --- | --- |
| `POST` | `/api/token/` | Public | 200 | Exchange a username and password for an access token and a refresh token |
| `POST` | `/api/token/refresh/` | Public | 200 | Exchange a refresh token for a new access token |
| `POST` | `/api/token/blacklist/` | Public | 200 | Blacklist a refresh token |
| `GET` | `/api/tasks/` | Required | 200 | List the caller's tasks |
| `POST` | `/api/tasks/` | Required | 201 | Create a task for the caller |
| `GET` | `/api/tasks/{id}/` | Required | 200 | Retrieve one of the caller's tasks |
| `PUT`, `PATCH` | `/api/tasks/{id}/` | Required | 200 | Update one of the caller's tasks |
| `DELETE` | `/api/tasks/{id}/` | Required | 204 | Delete one of the caller's tasks |
| `PUT`, `PATCH` | `/api/tasks/{id}/complete/` | Required | 200 | Mark one of the caller's pending tasks completed |

Unknown ids, and ids owned by someone else, return `404` with `{"detail": "No Task matches the given query."}`.

`GET /api/tasks/` returns a JSON array ordered by due date. Tasks that share a due date are ordered by the priority label, alphabetically: `High`, then `Low`, then `Medium`. The list has no search parameters and no pagination.

### Task fields

| Field | Type | Written by | Rules |
| --- | --- | --- | --- |
| `id` | integer | Server | Primary key |
| `title` | string | Client | Required, trimmed, at most 255 characters |
| `description` | string or null | Client | Optional. Blank text is stored as an empty string; omitting it stores null |
| `due_date` | datetime | Client | Required. ISO 8601. Must be in the future whenever it is sent |
| `priority` | string | Client | `Low`, `Medium`, or `High` |
| `status` | string | Client | `Pending` (default) or `Completed` |
| `completed_at` | datetime or null | Server | Set when the status becomes `Completed`. Cleared when the status returns to `Pending` |
| `owner` | integer | Server | User id of the caller. A value sent by the client is ignored |

`PUT` requires `title`, `due_date`, and `priority`. Fields you leave out of a `PUT` and that are optional, such as `description`, stay as they are. `PATCH` updates only the fields in the body.

`PUT` and `PATCH` on `/api/tasks/{id}/complete/` ignore the body. The task must currently be `Pending`. The response is the completed task. Calling it again returns `404`.

### Examples

Obtain a token. Use the username, not the email address.

```bash
curl -s -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"hassan","password":"replace-with-a-strong-password"}'
```

```json
{
  "refresh": "<refresh-token>",
  "access": "<access-token>"
}
```

Save the access token for the following calls:

```bash
ACCESS=$(curl -s -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"hassan","password":"replace-with-a-strong-password"}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["access"])')
```

Create a task. Choose a due date that is still in the future.

```bash
curl -s -X POST http://127.0.0.1:8000/api/tasks/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Prepare the proposal",
    "description": "Draft the scope and timeline.",
    "due_date": "2030-06-01T09:00:00Z",
    "priority": "High"
  }'
```

`201 Created`:

```json
{
  "id": 1,
  "title": "Prepare the proposal",
  "description": "Draft the scope and timeline.",
  "due_date": "2030-06-01T09:00:00Z",
  "priority": "High",
  "status": "Pending",
  "completed_at": null,
  "owner": 1
}
```

List the caller's tasks.

```bash
curl -s http://127.0.0.1:8000/api/tasks/ \
  -H "Authorization: Bearer $ACCESS"
```

`200 OK`:

```json
[
  {
    "id": 1,
    "title": "Prepare the proposal",
    "description": "Draft the scope and timeline.",
    "due_date": "2030-06-01T09:00:00Z",
    "priority": "High",
    "status": "Pending",
    "completed_at": null,
    "owner": 1
  }
]
```

Retrieve one task with `GET /api/tasks/1/`. The body is the same object as the create response.

Update fields with `PATCH`:

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/tasks/1/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "Content-Type: application/json" \
  -d '{"title": "Prepare the final proposal", "priority": "Low"}'
```

`200 OK`:

```json
{
  "id": 1,
  "title": "Prepare the final proposal",
  "description": "Draft the scope and timeline.",
  "due_date": "2030-06-01T09:00:00Z",
  "priority": "Low",
  "status": "Pending",
  "completed_at": null,
  "owner": 1
}
```

Mark that task complete:

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/tasks/1/complete/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "Content-Type: application/json" \
  -d '{}'
```

`200 OK`. `completed_at` is the UTC time of the request:

```json
{
  "id": 1,
  "title": "Prepare the final proposal",
  "description": "Draft the scope and timeline.",
  "due_date": "2030-06-01T09:00:00Z",
  "priority": "Low",
  "status": "Completed",
  "completed_at": "2026-11-30T07:44:06.602812Z",
  "owner": 1
}
```

Reopen it by setting the status back to pending:

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/tasks/1/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "Content-Type: application/json" \
  -d '{"status": "Pending"}'
```

`completed_at` in that response is `null`.

Delete the task. The response is `204 No Content` and the body is empty.

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE http://127.0.0.1:8000/api/tasks/1/ \
  -H "Authorization: Bearer $ACCESS"
```

Refresh an access token:

```bash
curl -s -X POST http://127.0.0.1:8000/api/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "<refresh-token>"}'
```

```json
{
  "access": "<access-token>"
}
```

Blacklist a refresh token. The response is `200` and the body is `{}`. A later refresh with that token returns `401` and `{"detail": "Token is blacklisted", "code": "token_not_valid"}`. The access token remains valid until it expires.

```bash
curl -s -X POST http://127.0.0.1:8000/api/token/blacklist/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "<refresh-token>"}'
```

### Errors

Missing credentials:

```json
{
  "detail": "Authentication credentials were not provided."
}
```

Wrong password:

```json
{
  "detail": "No active account found with the given credentials"
}
```

An invalid or expired access token:

```json
{
  "detail": "Given token not valid for any token type",
  "code": "token_not_valid",
  "messages": [
    {
      "token_class": "AccessToken",
      "token_type": "access",
      "message": "Token is invalid or expired"
    }
  ]
}
```

Those three responses use HTTP `401`.

A create request with a blank title, a past due date, and an unknown priority:

```json
{
  "title": ["This field may not be blank."],
  "due_date": ["The due date must be in the future."],
  "priority": ["\"Urgent\" is not a valid choice."]
}
```

A create request with an empty object:

```json
{
  "title": ["This field is required."],
  "due_date": ["This field is required."],
  "priority": ["This field is required."]
}
```

Validation errors use HTTP `400`.

## Project structure

```text
.
├── manage.py
├── requirements.txt
├── pyproject.toml
├── Pipfile
├── Dockerfile
├── entrypoint.sh
├── Procfile
├── .env.example
├── .github/workflows/ci.yml
├── CONTRIBUTING.md
├── LICENSE
├── task_management_API/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
└── tasks/
    ├── models.py
    ├── serializers.py
    ├── views.py
    ├── urls.py
    ├── admin.py
    ├── tests.py
    └── migrations/
```

`Procfile` starts Gunicorn and binds to `PORT` when that variable is set, otherwise port 8000.

## Contributing

Install the dependencies, copy `.env.example` to `.env`, and migrate as shown in the quick start. Before a pull request, run:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

GitHub Actions runs the same commands on every pull request. See [CONTRIBUTING.md](CONTRIBUTING.md) for the full workflow.

## License

Released under the MIT License. Copyright (c) 2026 Hassan Elwany. See [LICENSE](LICENSE).
