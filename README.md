# RoleFit

**Align. Optimize. Prepare.**

RoleFit is a career preparation platform for students, fresh graduates, and job seekers. The product will compare a candidate’s resume with a target job description, suggest evidence-based resume improvements, and provide job-specific interview practice.

The current milestone adds Supabase authentication, protected workspace routes, and PostgreSQL-backed profiles. Use the [Supabase setup guide](docs/SUPABASE_SETUP.md) to configure a development project, and see [build status](docs/BUILD_STATUS.md) for what has been verified.

## Stack and layout

| Path | Purpose |
| --- | --- |
| `frontend/` | Next.js App Router, React, strict TypeScript, Tailwind CSS, ESLint, npm |
| `backend/` | Python 3.12, FastAPI, SQLAlchemy, Psycopg, Alembic, Pytest, Ruff, uv |
| `docs/` | Product context, architecture, contracts, and milestone plan |
| `.github/workflows/` | Frontend and backend checks on pushes and pull requests |
| [AGENTS.md](AGENTS.md) | Shared instructions for coding agents |

Start with the [project context](docs/PROJECT_CONTEXT.md), [architecture](docs/ARCHITECTURE.md), and [development plan](docs/DEVELOPMENT_PLAN.md).

## Prerequisites

- Git and Node.js 24 with npm. Install Node.js through the [official download page](https://nodejs.org/en/download/).
- Python 3.12 and uv. Install uv using `winget install --id astral-sh.uv -e` in PowerShell or follow the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/) for macOS and Linux. Reopen your terminal after installation. If Python 3.12 is missing, run `uv python install 3.12`.

## Start the backend

Open a terminal at the repository root. On Windows PowerShell:

```powershell
cd backend
Copy-Item .env.example .env
uv sync --locked
uv run --no-sync uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --no-access-log
```

On macOS or Linux:

```bash
cd backend
cp .env.example .env
uv sync --locked
uv run --no-sync uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --no-access-log
```

Copy the example once, then keep your working configuration. The sync command creates `backend/.venv` and installs the locked packages. The `uv run` command uses that virtual environment automatically. To activate it manually, run `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash.

## Start the frontend

Open a second terminal at the repository root. On Windows PowerShell:

```powershell
cd frontend
Copy-Item .env.example .env.local
npm ci
npm run dev -- --hostname 127.0.0.1
```

On macOS or Linux:

```bash
cd frontend
cp .env.example .env.local
npm ci
npm run dev -- --hostname 127.0.0.1
```

| Local address | Purpose |
| --- | --- |
| [http://localhost:3000](http://localhost:3000) | Development landing page and live backend connection status |
| [http://localhost:8000/health](http://localhost:8000/health) | Service health |
| [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health) | Versioned API health |
| [http://localhost:8000/api/v1/info](http://localhost:8000/api/v1/info) | API metadata |
| [http://localhost:8000/api/v1/ready](http://localhost:8000/api/v1/ready) | Database and schema readiness |
| [http://localhost:8000/docs](http://localhost:8000/docs) | Interactive API documentation in development |

## Configuration

The frontend’s `NEXT_PUBLIC_API_BASE_URL` is a public browser value and defaults in the example to `http://localhost:8000/api/v1`. Restart the frontend after editing `.env.local`. Next.js embeds public values into production bundles at build time.

The backend reads `backend/.env`, with process environment variables taking precedence. `APP_ENV` controls API documentation and default CORS behavior. `LOG_LEVEL` sets application log verbosity. `CORS_ALLOWED_ORIGINS` is a JSON array of exact origins, including port where applicable. Public pages and health endpoints work before Supabase configuration. The workspace requires the Supabase values and migrated database described in the [setup guide](docs/SUPABASE_SETUP.md). Keep database passwords and operator credentials out of public frontend variables and Git.

## Run checks

From `backend/`:

```sh
uv sync --locked
uv run --no-sync ruff check .
uv run --no-sync pytest
```

From `frontend/`:

```sh
npm ci
npm run lint
npm run typecheck
npm run build
```

The production frontend can be previewed with `npm start` after building. The connection indicator is development-only.
