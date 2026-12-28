# Twiggy Genie

**An AI-powered food ordering assistant built with FastAPI, LangGraph, OpenAI, MCP, PostgreSQL, and React.**

Twiggy Genie helps users discover restaurants, explore menus, manage a cart, and place and track orders through a conversational interface. It combines an LLM-driven agent for understanding requests and choosing tools with backend services that enforce user, dietary, budget, and order-confirmation rules.

<p align="center">
  <a href="https://twiggy-genie-lovat-phi.vercel.app/">Live application</a> ·
  <a href="https://github.com/Ilham6703/twiggy-genie">Source code</a>
</p>

> **Demo scope:** The application uses its own restaurant and dish dataset and stores order records in its database. It is a demonstration ordering workflow, not a connection to restaurant point-of-sale systems, payment processors, or live delivery fleets. Delivery estimates are calculated approximations.

## What it does

- **Conversational restaurant discovery** — find open restaurants in the city saved to the user's profile.
- **Menu exploration** — retrieve menu items with dietary and allergen filtering.
- **Cart management** — add items, inspect the cart, and clear it when requested.
- **Order preview and confirmation** — review an order snapshot before placement; high-value orders require an additional confirmation.
- **Order management** — place, track, and cancel eligible orders.
- **Persistent conversations** — conversation history and pending order-confirmation state are stored server-side.
- **MCP access** — expose commerce capabilities as authenticated Model Context Protocol tools over Streamable HTTP.

## Architecture at a glance

```mermaid
flowchart TD
    U[User] --> FE[React + TypeScript frontend]
    FE --> API[FastAPI application]
    API --> AUTH[JWT authentication and profile]
    API --> CHAT[Chat API]
    CHAT --> DB[(PostgreSQL)]
    CHAT --> LG[LangGraph agent]
    LG --> LLM[OpenAI model]
    LG --> TOOLS[Commerce tool execution]
    TOOLS --> SVC[Restaurant, cart, order and safety services]
    SVC --> DB
    MCP[MCP Streamable HTTP endpoint] --> SVC
    MCP --> DB
```

For the detailed request lifecycle, state handling, and safety boundaries, see [ARCHITECTURE.md](./ARCHITECTURE.md).

## Technology stack

| Area | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| API | Python, FastAPI, Uvicorn |
| Agent orchestration | LangGraph |
| LLM and tool selection | OpenAI API |
| Tool interoperability | MCP Python SDK (`mcp<2`), Streamable HTTP |
| Persistence | PostgreSQL, SQLAlchemy, Psycopg |
| Validation and settings | Pydantic, pydantic-settings |
| Authentication | JWT, PBKDF2-SHA256 password hashing |
| Tests and evaluations | pytest, HTTPX, custom evaluation runner |
| Deployment | Vercel (frontend), Render (backend), Supabase PostgreSQL |

## Repository structure

```text
.
├── app/
│   ├── agent/          # LangGraph state, prompts, and agent workflow
│   ├── api/            # Authentication and chat API routes
│   ├── core/           # Configuration and security helpers
│   ├── db/             # SQLAlchemy models, database setup, seed script
│   ├── mcp/            # Authenticated MCP server
│   ├── services/       # Restaurant, cart, order, and safety logic
│   └── main.py         # FastAPI application entry point
├── data/               # Restaurant and dish CSV datasets; intent cases
├── evals/              # Evaluation runner, cases, and latest result output
├── frontend/           # React + TypeScript application
├── tests/              # API, service, safety, MCP, and isolation tests
├── .env.example        # Backend environment variable template
├── requirements.txt
├── README.md
└── ARCHITECTURE.md
```

## Run locally

### Prerequisites

- Python 3.10+ (use the version supported by your deployment environment)
- Node.js and npm
- PostgreSQL database
- OpenAI API key

### 1. Clone and configure the backend

```bash
git clone https://github.com/Ilham6703/twiggy-genie.git
cd twiggy-genie
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install dependencies and create your local environment file:

```bash
pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell, use `Copy-Item .env.example .env` instead of `cp` if needed.

Set the values in `.env`:

```env
APP_NAME=Twiggy Genie
ENVIRONMENT=development
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4o-mini
JWT_SECRET_KEY=replace_with_a_long_random_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Use your own database credentials and a strong, random JWT secret. Never commit `.env` or real credentials.

### 2. Initialize the database and load sample data

```bash
python -m app.db.seed
```

The seed script creates the SQLAlchemy tables and imports restaurant and dish records from `data/restaurants.csv` and `data/dishes.csv`.

### 3. Start the backend

```bash
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`. Useful endpoints:

- `GET /health` — health check
- `POST /api/auth/signup` — create an account
- `POST /api/auth/login` — log in
- `GET /api/profile` — retrieve the authenticated profile
- `PATCH /api/profile` — update profile preferences
- `POST /api/chat` — send a message to the assistant
- `/mcp` — authenticated MCP Streamable HTTP endpoint

Interactive API documentation is available at `http://localhost:8000/docs` while the backend is running.

### 4. Start the frontend

Open a second terminal:

```bash
cd frontend
npm install
```

Create `frontend/.env` and point it at the backend:

```env
VITE_API_URL=http://localhost:8000
```

Then run:

```bash
npm run dev
```

Vite prints the local frontend URL (normally `http://localhost:5173`).

## MCP tools

The authenticated MCP server exposes these tools:

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search open restaurants in the authenticated user's profile city |
| `get_menu` | Retrieve a restaurant menu filtered against the user's profile |
| `add_to_cart` | Add a selected dish and quantity to the cart |
| `view_cart` | Inspect the active cart |
| `preview_order` | Validate the cart and create a time-limited confirmation snapshot |
| `place_order` | Place an order using a valid confirmation ID and required approval |
| `track_order` | Retrieve an order belonging to the authenticated user |
| `cancel_order` | Cancel an eligible order belonging to the authenticated user |

The LangGraph agent also has a `clear_cart` tool for explicitly requested cart clearing. MCP is mounted at `/mcp` and requires an `Authorization: Bearer <JWT>` header.

## Safety and order integrity

- Dietary preferences and allergen restrictions are checked in backend services, not left solely to the LLM.
- Cart contents are revalidated against current menu data, restaurant availability, and the user's budget before order preview.
- Order preview creates a snapshot and a confirmation ID that expires after five minutes.
- Order placement checks the confirmation ID and user ownership. The agent workflow also requires explicit confirmation in a later turn after preview.
- Orders above ₹2,000 require a separate high-value confirmation step.
- Conversation history and pending confirmation state are loaded from the database for the authenticated user; clients do not submit trusted message history.

These controls reduce reliance on model instructions for sensitive state changes. See [ARCHITECTURE.md](./ARCHITECTURE.md) for implementation details.

## Tests and evaluation

Run the automated test suite from the repository root:

```bash
pytest -q
```

Run the conversational evaluation suite:

```bash
python -m evals.run_evals
```

Evaluation cases are maintained in `evals/test_cases.json`; the runner writes its latest output under `evals/results/`. Results depend on the current code, dataset, model response, and environment. Run the tests and evaluations in your own environment before relying on a reported pass rate.

## Deployment

The current deployment separates the frontend and backend:

- **Frontend:** Vercel — <https://twiggy-genie-lovat-phi.vercel.app/>
- **Backend:** Render — <https://twiggy-genie-w1f8.onrender.com/>
- **Database:** Supabase PostgreSQL

Configure the backend environment variables from `.env.example` in the hosting provider. Configure `VITE_API_URL` in the frontend deployment to point to the backend URL, then build the frontend with:

```bash
npm run build
```

For a backend deployment, use the repository's Python dependencies and start the ASGI app with an appropriate Uvicorn command, for example:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Ensure the production database URL, OpenAI key, and JWT secret are configured securely. The current CORS allowlist in `app/main.py` contains the local Vite origins; update it deliberately for the deployed frontend domain before deploying a cross-origin production setup.

## Configuration reference

| Variable | Purpose |
|---|---|
| `APP_NAME` | FastAPI application name |
| `ENVIRONMENT` | Environment label |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection string |
| `OPENAI_API_KEY` | OpenAI API authentication |
| `OPENAI_MODEL` | Model used by the agent (default: `gpt-4o-mini`) |
| `JWT_SECRET_KEY` | Secret used to sign access tokens |
| `JWT_ALGORITHM` | JWT signing algorithm (default: `HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime (default: `60`) |
| `VITE_API_URL` | Frontend API base URL; set in `frontend/.env` |

## Known scope and limitations

- Restaurant and dish information comes from the repository's local CSV dataset.
- Delivery time is an estimate based on preparation time and geographic distance; it is not a live courier ETA.
- The project does not integrate a payment gateway or a restaurant's live ordering/POS platform.
- The assistant depends on the configured OpenAI API key and model availability.

## License

No license file is currently included in the repository. Contact the repository owner before reusing or redistributing the project.
