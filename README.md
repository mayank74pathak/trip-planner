# Trip Planner

[![CI](https://github.com/mayank74pathak/trip-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/mayank74pathak/trip-planner/actions/workflows/ci.yml)

A full-stack trip planning app. Users sign up, create trips (destination, dates, number of travelers, budget), and generate a day-by-day itinerary with AI. The itinerary is produced by an OpenAI model that can call tools on a separate **MCP (Model Context Protocol) server** to look up attractions and estimate trip costs against the budget.

## Features

- Account registration and login with JWT authentication: 30-minute access tokens, 7-day refresh tokens, and silent token refresh in the frontend
- Input validation on every endpoint (dates, trip length, travelers, budget, no trips in the past), with readable error messages in the UI
- Create, view, edit and delete trips (each user sees only their own trips)
- AI-generated itineraries organized by day, with morning, afternoon and evening plans, estimated costs, a budget summary and travel tips
- Itineraries saved to PostgreSQL, so they can be reopened later
- MCP tool server the model calls while planning:
  - `search_attractions`: sample attractions for supported destinations (Goa, Jaipur, Delhi)
  - `estimate_trip_cost`: breaks costs down into accommodation, food, transport and activities (in INR) and checks them against the budget

## Architecture

```
┌──────────────┐   REST + JWT    ┌──────────────────┐  Streamable HTTP  ┌──────────────┐
│   Frontend   │ ──────────────▶ │     Backend      │ ────────────────▶ │  MCP server  │
│ React + Vite │                 │     FastAPI      │                   │   FastMCP    │
└──────────────┘                 └──────────────────┘                   └──────────────┘
                                    │          │
                                    ▼          ▼
                              PostgreSQL   OpenAI Responses API
```

When a user generates an itinerary, the backend connects to the MCP server, discovers its tools, and hands them to the OpenAI model as function tools. The backend runs the model's tool calls on the MCP server and passes the results back, for up to 6 rounds, until the model returns the finished itinerary.

## Tech stack

| Layer      | Technologies                                                                            |
| ---------- | --------------------------------------------------------------------------------------- |
| Frontend   | React 19, Vite, React Router, Axios                                                     |
| Backend    | FastAPI, SQLAlchemy, PostgreSQL (psycopg), Pydantic, python-jose (JWT), pwdlib (Argon2) |
| AI         | OpenAI Responses API (default model `gpt-5-mini`), MCP Python SDK                       |
| MCP server | `mcp` FastMCP over Streamable HTTP                                                      |
| Database   | PostgreSQL, Alembic migrations                                                          |
| Quality    | pytest (74 tests, mocked LLM), ruff, ESLint, GitHub Actions CI                          |
| Running it | Docker Compose (Postgres, MCP server, backend, nginx frontend)                          |

## Project structure

```
trip-planner/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, CORS, routers
│   │   ├── database.py        # SQLAlchemy engine and session
│   │   ├── models/            # User, Trip, Itinerary tables
│   │   ├── schemas/           # Pydantic request/response models
│   │   ├── routes/            # /auth and /trips endpoints
│   │   └── services/          # auth, itinerary prompt, MCP + OpenAI client
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/             # Login, Register, Dashboard, CreateTrip, EditTrip
│   │   ├── services/api.js    # Axios client with JWT interceptor
│   │   └── App.jsx            # Routes and protected-route wrapper
│   └── package.json
└── mcp-server/
    ├── server.py              # MCP tools: search_attractions, estimate_trip_cost
    └── requirements.txt
```

## Quick start with Docker

The easiest way to run everything: Postgres, the MCP server, the backend and the frontend.

```bash
cp .env.example .env      # then fill in SECRET_KEY and OPENAI_API_KEY
docker compose up --build
```

Open http://localhost:5173 (app) and http://localhost:8000/docs (API). The backend applies database migrations automatically on startup.

## Getting started (without Docker)

### Prerequisites

- Python 3.10+
- Node.js 20+
- A PostgreSQL database
- An OpenAI API key

### 1. MCP server

```bash
cd mcp-server
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python server.py
```

The server listens on port `8001` by default (set `PORT` to change it), and its MCP endpoint is `http://127.0.0.1:8001/mcp`.

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/trip_planner
SECRET_KEY=replace-with-a-long-random-string
ALGORITHM=HS256
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-5-mini
MCP_SERVER_URL=http://127.0.0.1:8001/mcp
```

Create the database tables, then run the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Interactive API docs are at http://127.0.0.1:8000/docs. `http://localhost:5173` is allowed by CORS by default; set `CORS_ORIGINS` (comma-separated) to change the allowed origins.

### 3. Frontend

```bash
cd frontend
npm install
```

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Start the dev server:

```bash
npm run dev
```

Open http://localhost:5173.

## Running tests

```bash
cd backend && python -m pytest       # 64 API tests: in-memory database, mocked LLM, no API key needed
cd mcp-server && python -m pytest    # 10 MCP tool tests
```

Linting: `ruff check .` (backend and mcp-server) and `npm run lint` (frontend). GitHub Actions runs all of these on every push and pull request.

## Environment variables

| Variable                      | Service    | Description                                           |
| ----------------------------- | ---------- | ----------------------------------------------------- |
| `DATABASE_URL`                | Backend    | SQLAlchemy connection URL for PostgreSQL              |
| `SECRET_KEY`                  | Backend    | Secret used to sign JWTs                              |
| `ALGORITHM`                   | Backend    | JWT algorithm (default `HS256`)                       |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend    | Access token lifetime (default `30`)                  |
| `REFRESH_TOKEN_EXPIRE_DAYS`   | Backend    | Refresh token lifetime (default `7`)                  |
| `CORS_ORIGINS`                | Backend    | Comma-separated frontend URLs allowed to call the API |
| `OPENAI_API_KEY`              | Backend    | OpenAI API key                                        |
| `OPENAI_MODEL`                | Backend    | Model used for itineraries (default `gpt-5-mini`)     |
| `MCP_SERVER_URL`              | Backend    | MCP endpoint (default `http://127.0.0.1:8001/mcp`)    |
| `PORT`                        | MCP server | Port to listen on (default `8001`)                    |
| `VITE_API_BASE_URL`           | Frontend   | Base URL of the backend API                           |

## API reference

All `/trips` endpoints need an `Authorization: Bearer <token>` header.

| Method   | Endpoint                              | Description                                                                    |
| -------- | ------------------------------------- | ------------------------------------------------------------------------------ |
| `POST`   | `/auth/register`                      | Create an account (`name`, `email`, `password`)                                |
| `POST`   | `/auth/login`                         | Log in and receive an access token and a refresh token                         |
| `POST`   | `/auth/refresh`                       | Exchange a refresh token for a new pair of tokens                              |
| `GET`    | `/auth/me`                            | Get the logged-in user                                                         |
| `GET`    | `/trips/`                             | List the current user's trips                                                  |
| `POST`   | `/trips/`                             | Create a trip (`destination`, `start_date`, `end_date`, `travelers`, `budget`) |
| `GET`    | `/trips/{trip_id}`                    | Get one trip                                                                   |
| `PUT`    | `/trips/{trip_id}`                    | Update a trip (any field)                                                      |
| `DELETE` | `/trips/{trip_id}`                    | Delete a trip and its itinerary                                                |
| `POST`   | `/trips/{trip_id}/generate-itinerary` | Generate (or regenerate) and save the AI itinerary                             |
| `GET`    | `/trips/{trip_id}/itinerary`          | Get the saved itinerary                                                        |

## Deployment

The frontend is deployed on Vercel. The MCP server reads the `PORT` Render assigns, so it can run as a Render web service. The backend can be hosted anywhere that runs FastAPI. Point its `MCP_SERVER_URL` at the deployed MCP server's `/mcp` endpoint, and add the frontend's domain to the CORS `allow_origins` list.

## Limitations

- Attraction data is a small built-in sample covering Goa, Jaipur and Delhi. Other destinations rely on the model's own knowledge.
- All costs are estimates. The app does not check live prices, availability or bookings.

## Evaluation

The itinerary generator is measured, not just eyeballed. `backend/evals/` contains:

- **Dataset**: 30 trips in `dataset.jsonl` (19 normal, 11 edge cases: impossible budgets,
  30-day trips, 50 travelers, unknown towns, ambiguous names)
- **Graders**: 8 rule-based checks in `graders.py` (every day covered, dates in order,
  morning/afternoon/evening, costs add up, budget is honest, a stay cost every night,
  no negative costs)
- **Runner**: `run_evals.py` calls the real generator (same prompt, MCP tools and model
  as the app), grades each itinerary and saves a report to `evals/results/`

```bash
# needs the MCP server running and OPENAI_API_KEY set
cd backend
python -m evals.run_evals --limit 3        # quick check
python -m evals.run_evals --tag edge       # one group
python -m evals.run_evals                  # all 30 trips (about 6 minutes)
```

### Results (gpt-6.1-terra, 30 trips; one change at a time)

| Version          | Change                                                         | Passing every check |
| ---------------- | -------------------------------------------------------------- | ------------------- |
| v1               | baseline                                                       | 27/30 (90%)         |
| v2               | prompt: budget as a hard limit                                 | 28/30 (93%)         |
| v2 + code totals | code computes day and trip totals instead of the model         | 29/30 (97%)         |
| v3               | `fits_budget` field; prompt allows honest over-budget warnings | 30/30 (100%)        |

What the evals found:

- **Silent overspending**: v1 went over impossible budgets without saying so.
- **Specification gaming**: with a hard budget limit, the model invented a free stay
  "with friends" and bent its price estimates to land exactly on the budget. It passed
  the budget check but was misleading, and was only found by reading the outputs.
- **Arithmetic errors**: about 1 in 30 itineraries had a wrong total, on a different
  trip each run. Fixed in code (`recompute_totals`), not in the prompt.
- **Honest warnings**: v3 returns `fits_budget: false` with how much more is needed;
  the UI shows a warning. The grader only accepts this for edge cases, so the model
  can't avoid the budget by flagging every trip.

Notes: each row is a single run, so a difference of one trip is within run-to-run noise.
v3 also changed the budget check ("within budget" became "budget is honest"), so its
budget score is not directly comparable with v1 and v2. The checks test structure and
honesty, not quality: LLM-as-judge and cost-realism checks are planned next.

### LLM-as-judge

Once the rule-based checks reached 30/30 they could no longer show improvements, so
`evals/judge.py` adds an LLM judge. It scores each itinerary from 1 to 5 on **cost
realism**, **feasibility** and **budget use**, with a written reason first (structured
output). The judge provider is configurable (`JUDGE_MODEL`, `JUDGE_BASE_URL`,
`JUDGE_API_KEY`), so a different model family can grade the generator.

```bash
python -m evals.run_evals --judge                       # rule checks + judge
python -m evals.judge_agreement show hong-kong-4d-solo  # read a plan without the judge's scores
python -m evals.judge_agreement compare                 # your scores vs the judge's
```

**Validating the judge.** I scored itineraries myself, blind, with the same rubric. The
judge agreed within 1 point on 9 of 9 scores (3 itineraries, a small sample). The
disagreements led to **rubric v2**: the budget covers costs at the destination only
(flights excluded), and an honest "over budget" flag on an impossible budget is not
marked down.

**Results (international trips, rubric v2):**

| Prompt                                 | Cost realism | Feasibility | Budget use |
| -------------------------------------- | ------------ | ----------- | ---------- |
| v3                                     | 3.7          | 4.3         | 2.9        |
| v4: budget covers the destination only | 4.0          | 4.1         | **4.4**    |

Full set with prompt v4 (37 trips, 7 international): 37/37 pass every rule check, all
3 impossible budgets are honestly flagged, and the judge averages 3.8 / 4.4 / 4.4
(two separate runs gave almost identical averages).

**What the judge caught that rule checks can't:** budget notes contradicting the numbers,
prices copied across very different places, a museum placed in the wrong city, and
monument entry fees at foreign-visitor rates. The last two are the motivation for adding
retrieval (RAG) next.

**Reliability:** about 1 in 7 trips hit an MCP connection timeout. Generation now retries
once, for connection errors only: in the final run all 5 timeouts recovered (0 errors).

## RAG: verified city guides

**Problem:** the judge found the model guessing entry fees from memory (often old,
pre-2026 prices) and sometimes placing attractions in the wrong city.

**Design**

```
backend/knowledge/guides/*.md  ──ingest──►  pgvector (guide_chunks)  ──►  MCP tool search_travel_guide  ──►  model
   source of truth, in Git          embeddings (text-embedding-3-small)     city filter + vector search
```

- **Markdown guides** (Jaipur, Udaipur, Kochi): one `##` section = one chunk; every
  section has sources and a `checked` date. Rules in `backend/knowledge/README.md`,
  enforced by tests.
- **Ingest** (`python -m app.knowledge.ingest`) embeds each section with its city and title
  (contextual chunk headers) and rebuilds the table, so the database always matches the files.
- **Agentic RAG:** the model calls `search_travel_guide(destination, question)` when it needs
  a fact. The search filters by city first (metadata filter), then ranks by cosine distance
  (`<=>`). Unknown cities get an honest "no verified guide" answer.

**Results** (prompt v4 → v5, the 6 eval trips to cities with a guide, LLM judge 1–5)

|                   | Before (no RAG) | After (RAG) |
| ----------------- | --------------- | ----------- |
| cost_realism      | 3.33            | **3.7**     |
| feasibility       | 4.0             | **4.5**     |
| budget_use        | 4.33            | 4.2         |
| all 8 rule checks | 6/6             | 6/6         |

**Fact check:** plans used the 2026 revised fees that exist only in the guides (Amber Fort
₹1,000 and Hawa Mahal ₹600 for foreign visitors, where older websites say ₹500 and ₹200).
No Jaipur plan included the Udaipur puppet show, and Mattancherry Palace was never visited
on its closed day.

**Limitations**

- Small sample (6 trips), so the score changes are directional, not proof.
- The trip request doesn't say whether travelers are Indian or foreign, so a plan can mix
  both fee types.
- The city filter matches exact names: a trip to "Kerala" doesn't find the Kochi guide.
- Only 3 cities are covered so far. Adding a city means adding one Markdown file and
  running ingest again, with no code changes.

**Live demo:** https://trip-planner-delta-ivory.vercel.app
(free hosting: the first request after a quiet period can take about a minute while the servers wake up)

| Part                    | Hosted on |
| ----------------------- | --------- |
| Frontend (React + Vite) | Vercel    |
| Backend API (FastAPI)   | Render    |
| MCP tool server         | Render    |
| Postgres + pgvector     | Render    |

## License

[MIT](LICENSE) © 2026 Mayank Pathak
