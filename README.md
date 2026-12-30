# Intervux AI

![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11-blue?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/Frontend-React-61DAFB?style=flat-square&logo=react&logoColor=black)

Intervux AI runs spoken mock interviews in the browser. A candidate uploads a
resume, an avatar asks questions based on it, and each answer is transcribed,
scored, and used to choose the next question. Recruiters and admins get separate
dashboards.

The project is under active development and has not been qualified for production.
The [remediation plan](docs/INTERVUX_AI_REMEDIATION_PLAN.md) lists what is done and
what is still open.

- [What it does](#what-it-does)
- [Quickstart with Docker](#quickstart-with-docker)
- [Known limitations](#known-limitations)
- [Manual setup](#manual-setup)
- [Architecture](#architecture)
- [Tests](#tests)
- [Documentation](#documentation)

## What it does

| Who | Features |
|---|---|
| Candidate | Sign up, upload a resume, apply to jobs, take a mock interview over a WebSocket, and read the scores, report, and interview history. |
| Recruiter | Manage job posts, see scored applicants, invite candidates, and view interview reports, comparisons, and a decision summary. Access is limited to job posts the recruiter owns. |
| Admin | View the evaluation dashboard, log and compare model experiments, and see system metrics. |

The free mock interviews are practice, and only the candidate sees them. A recruiter's
invite link leads to a direct interview for that job, whose result goes to the
recruiter. Recruiters create a job on the Jobs page, open it, and create an invite
link for each person. Intervux does not send email, so the recruiter copies the link
and sends it. The [API](http://localhost:8000/docs) returns the same link as
`/invite/<token>`; its full address is `http://localhost:5173/#/invite/<token>`. See
[Architecture](docs/ARCHITECTURE.md#where-the-data-ends-up).

Candidates can also apply on their own Jobs page. The app scores the profile against the
job's required skills and experience level, and anyone who reaches the pass mark the
recruiter set is invited to the direct interview straight away, inside the app. A job
without a pass mark stays hidden from candidates.

## Quickstart with Docker

You need [Git](https://git-scm.com/) and
[Docker with Compose v2](https://docs.docker.com/get-started/get-docker/). For
model-generated questions and scoring you also need a Google Gemini API key.

### 1. Clone the repository

```bash
git clone https://github.com/VisionExpo/intervux-ai.git
cd intervux-ai
```

### 2. Create the two environment files

Compose reads one file for the backend and one for the frontend. Git ignores
both, so they do not exist in a fresh clone.

```bash
# macOS / Linux
cp .env.docker.example .env.docker
cp frontend/.env.production frontend/.env.docker
```

```powershell
# Windows (PowerShell)
Copy-Item .env.docker.example .env.docker
Copy-Item frontend/.env.production frontend/.env.docker
```

The frontend file already points at `http://localhost:8000` and needs no edits.

### 3. Fill in `.env.docker`

| Variable | Required | Value |
|---|---|---|
| `POSTGRES_PASSWORD` | Yes | A password you choose. Letters and digits only avoids escaping it in the URL below. |
| `DATABASE_URL` | Yes | `postgresql://intervux:<POSTGRES_PASSWORD>@db:5432/intervux`. The host is `db`, the Compose service name. |
| `JWT_SECRET_KEY` | Yes | A long random string, for example from `openssl rand -hex 32`. The backend refuses to start without it. |
| `FLOWER_BASIC_AUTH` | Yes | `user:password` for the Celery monitor. |
| `GOOGLE_API_KEY` | For AI features | Your Gemini API key. |
| `ENABLE_DEMO_USERS`, `DEMO_ADMIN_PASS`, `DEMO_RECRUITER_PASS` | For the admin and recruiter pages | See [Signing in](#5-open-the-app-and-sign-in). |

Do not commit this file.

### 4. Start the stack

On Linux, create the mounted folders first, so that Docker does not create them as
root:

```bash
mkdir -p uploads logs
```

The containers run as user ID 1000. If yours differs (check with `id -u`), also run
`sudo chown 1000 uploads logs`.

Then start everything:

```bash
docker compose --env-file .env.docker up --build
```

The `--env-file` flag is needed because Compose uses these values itself. The
backend applies database migrations when it starts.

### 5. Open the app and sign in

| Service | URL |
|---|---|
| App | <http://localhost:5173> |
| API documentation | <http://localhost:8000/docs> |
| Readiness check (database and Redis) | <http://localhost:8000/ready> |
| Celery monitor (Flower) | <http://localhost:5555>, using your `FLOWER_BASIC_AUTH` login |

**Candidates** create an account on the sign-up page. A new account has three mock
interviews.

**Admins and recruiters** have no sign-up page and there are no default passwords.
For local use, turn on the demo accounts in `.env.docker` and recreate the
containers:

```env
ENABLE_DEMO_USERS=true
DEMO_ADMIN_PASS=<choose a password>
DEMO_RECRUITER_PASS=<choose a password>
```

The accounts are `admin@intervux.ai` and `recruiter@intervux.ai`. An account exists
only when its own password is set, and both stay off when `ENV=production`.

## Known limitations

- **No live transcript appears under Docker while a candidate speaks.** The backend and worker do not share the temporary folder that holds the audio. The answer is still transcribed in the backend when the candidate finishes speaking.
- **Avatar speech needs internet access** with the default voice service.

## Manual setup

Use this to run the backend and frontend directly on your machine.

You need:

- Python 3.10 or 3.11. CI uses 3.10 and the Docker image uses 3.11. Installing the pinned packages failed on 3.13.
- Node.js 20.19 or later, or 22.13 or later.
- PostgreSQL and Redis running locally, with an empty database for the app.

### Backend

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt
```

On Windows, also run `pip install -r requirements/windows.txt`.

Create `.env` in the repository root, using your own database user and password:

```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/intervux
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_hex(32))">
GOOGLE_API_KEY=<your Gemini API key>
```

Start the API from the repository root. It applies migrations on startup.

```bash
uvicorn backend.main:app --reload
```

Start the worker in a second terminal with the same virtual environment. It
handles avatar speech and live transcription.

```bash
celery -A backend.core.celery_app:celery_app worker -l info
```

On Windows, add `-P solo`, because Celery's default worker pool does not support
Windows.

### Frontend

The app needs to know the API address. Without `frontend/.env.local`, sign-in
requests go to the wrong place.

```bash
cd frontend
cp .env.production .env.local     # Windows: Copy-Item .env.production .env.local
npm install
npm run dev
```

## Architecture

```mermaid
flowchart LR
    Browser[React app] -->|REST| API[FastAPI backend]
    Browser <-->|WebSocket /ws/interview| API
    API -->|live session and ownership| Redis[(Redis)]
    API -->|accounts, ownership, results| PG[(PostgreSQL)]
    API -->|questions and scoring| LLM[Gemini or local model]
    API -->|speech tasks| Redis
    Redis --> Worker[Celery worker]
    Worker -->|speech and partial transcripts| Redis
```

`InterviewGateway` handles the interview WebSocket. PostgreSQL decides which
connection owns an interview, Redis holds the state while it runs, and the final
scores and transcript go to the `mock_interviews` table. Scoring runs in the
backend process, not in the Celery worker.

`backend/modules/interview` also contains a domain aggregate, repository classes,
and projections. The live gateway does not use them.

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) follows an interview step by step and
names the code involved.

### Project layout

```text
backend/
  main.py                  App factory, routers, and WebSocket endpoints
  api/                     Middleware, and the auth, system, and diagnostics routes
  modules/                 Candidate, recruiter, admin, analytics, and interview code
  ai/                      Interview engine and resume parser
  core/                    LLM calls, scoring, security, Celery, and logging
  services/                Speech, Redis, and dashboard services
  infrastructure/          Database models, startup, and migration runner
  db/alembic/              Database migrations
  tests/                   Domain and projection tests
frontend/src/              React app, built with Vite
tests/                     API, security, and WebSocket tests
docs/                      Architecture, plans, and decision records
docker-compose.yaml        Local stack
```

## Tests

The [CI workflow](.github/workflows/tests.yml) runs the backend tests, a database
migration, the frontend build, and the frontend tests on each push and pull request.

To run them yourself:

```bash
# Backend, from the repository root
pip install -r backend/requirements.txt -r requirements/test.txt
pytest

# Frontend, from frontend/
npm install
npm run build
npm test
```

The backend tests use SQLite. Two interview ownership tests need PostgreSQL and
Redis, and are skipped unless `OWNERSHIP_TEST_DATABASE_URL` and
`OWNERSHIP_TEST_REDIS_URL` are set.

`npm run lint` still reports existing errors, so CI does not run it.

## Documentation

- [Architecture](docs/ARCHITECTURE.md): how the running system works, taken from the code.
- [Developer workflow](docs/dev-flow.md): everyday commands, ports, and settings.
- [Remediation plan](docs/INTERVUX_AI_REMEDIATION_PLAN.md): completed and open work.
- [Documentation index](docs/README.md): component notes, decision records, and design documents.

## License

[MIT](LICENSE). Created by Vishal Gorule.
