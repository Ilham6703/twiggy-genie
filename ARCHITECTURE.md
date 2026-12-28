# Twiggy Genie — System Architecture

This document describes the implemented architecture of Twiggy Genie: the browser client, FastAPI application, LangGraph agent, PostgreSQL persistence, commerce services, and authenticated MCP interface.

## 1. System overview

Twiggy Genie uses an application-layer architecture rather than a collection of independent microservices. The frontend communicates with one FastAPI backend. The backend coordinates authentication, conversation persistence, agent execution, and commerce operations. The LangGraph agent uses OpenAI tool calling to decide which application capability to invoke; the actual operations are executed by Python services and SQLAlchemy against PostgreSQL.

```mermaid
flowchart TB
    subgraph Client
      Browser[React + TypeScript + Vite]
    end
    subgraph Backend[FastAPI application]
      Auth[Authentication and profile routes]
      Chat[Chat route]
      Agent[LangGraph StateGraph]
      MCP[MCP Streamable HTTP server]
      Services[Domain services]
      Security[JWT and request identity]
    end
    subgraph Persistence
      DB[(PostgreSQL)]
      CSV[Restaurant and dish CSV files]
    end
    LLM[OpenAI API]
    Browser -->|HTTPS / JSON + JWT| Auth
    Browser -->|HTTPS / JSON + JWT| Chat
    Auth --> Security
    Chat --> Security
    Chat --> DB
    Chat --> Agent
    Agent <--> |model/tool calls| LLM
    Agent --> Services
    MCP --> Security
    MCP --> Services
    Services --> DB
    CSV -->|seed script| DB
```

## 2. Main components

### Frontend

The frontend is a React and TypeScript single-page application built with Vite. Its components cover authentication, chat composition and display, the conversation window, order display, profile editing, and navigation. `frontend/src/services/api.ts` centralizes HTTP calls and reads the backend base URL from `VITE_API_URL` (falling back to `http://localhost:8000`). Authenticated requests send the JWT as a bearer token.

### FastAPI application

`app/main.py` creates the FastAPI application, starts the MCP session manager during application lifespan, registers the authentication and chat routers, exposes `GET /health`, and mounts the MCP ASGI application at `/mcp`.

The HTTP API currently includes:

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/auth/signup` | Create a user and return an access token and profile |
| `POST` | `/api/auth/login` | Authenticate credentials and return an access token and profile |
| `GET` | `/api/profile` | Read the authenticated user's profile |
| `PATCH` | `/api/profile` | Update profile preferences |
| `POST` | `/api/chat` | Submit a message and execute the agent |
| `GET` | `/health` | Application health response |
| MCP | `/mcp` | Streamable HTTP MCP endpoint protected by bearer authentication |

### Agent layer

The agent implementation is in `app/agent/graph.py`; state and system instructions are separated into `state.py` and `prompts.py`. The graph uses LangGraph's `StateGraph` and the OpenAI client. The model receives the conversation and relevant user-profile context, and may return tool calls. Tool execution is routed to the application's domain services.

The LLM is responsible for interpreting natural language, deciding when a tool is useful, extracting tool arguments, and composing conversational responses. The backend remains authoritative for authentication, ownership, dietary and allergen checks, budget enforcement, cart validation, confirmation validity, and database writes.

### Domain services

- `restaurant_service.py` — restaurant discovery, menu retrieval, and restaurant ETA calculation.
- `safety_service.py` — dietary compatibility and normalized allergen matching.
- `cart_service.py` — active-cart operations.
- `order_service.py` — cart validation, order preview, confirmation, placement, tracking, cancellation, and ETA calculation.

The agent and MCP server call these services rather than maintaining separate business rules for the same operations.

### Persistence and data loading

SQLAlchemy models and database configuration live in `app/db/`. PostgreSQL stores users, profiles, conversations, carts, cart items, orders, order items, and order-confirmation records. Restaurant and dish catalogue data is supplied as CSV files under `data/` and loaded by `python -m app.db.seed`.

The seed script creates tables from SQLAlchemy metadata and merges restaurant and dish rows from the CSV datasets. It is suitable for initializing the demonstration dataset; schema evolution in a production system should use controlled migrations.

## 3. Chat request lifecycle

```mermaid
sequenceDiagram
    participant U as User
    participant UI as React client
    participant API as FastAPI /api/chat
    participant DB as PostgreSQL
    participant G as LangGraph agent
    participant M as OpenAI model
    participant S as Domain services

    U->>UI: Send message
    UI->>API: POST message + conversation_id (Bearer JWT)
    API->>API: Validate JWT and resolve current user
    API->>DB: Load conversation owned by user
    Note over API,DB: History and confirmation state are loaded server-side
    API->>G: Messages + user_id + pending confirmation state
    G->>M: Conversation and profile context
    M-->>G: Assistant response and/or tool call
    opt Model requests a tool
      G->>S: Execute selected operation for authenticated user
      S->>DB: Read/write domain records
      DB-->>S: Result
      S-->>G: Tool result
      G->>M: Continue with tool result
      M-->>G: Final assistant response
    end
    G-->>API: Updated messages and confirmation state
    API->>DB: Persist conversation and state
    API-->>UI: reply + conversation_id
    UI-->>U: Display response
```

### Conversation ownership and persistence

When a request includes a `conversation_id`, the chat route queries for a conversation matching both that ID and the authenticated user's ID. If it does not belong to the user, the API returns `404`. If no ID is supplied, a new conversation is created.

The backend loads message history from the database, appends the new user message, and passes that trusted history to the agent. The client does not supply the authoritative conversation history. After the agent finishes, the backend persists the updated messages, pending confirmation ID, and high-value confirmation state.

The conversation row is selected with a database row lock when an existing conversation is loaded, helping serialize concurrent updates to the same conversation.

## 4. Agent tool workflow

The agent's OpenAI function definitions include:

| Tool | Backend operation |
|---|---|
| `search_restaurants` | Search open restaurants in the user's profile city |
| `get_menu` | Retrieve menu items filtered by dietary/allergen profile |
| `add_to_cart` | Add a dish and quantity to the active cart |
| `view_cart` | Return the active cart |
| `clear_cart` | Clear the active cart after an explicit request |
| `preview_order` | Validate cart and create a confirmation snapshot |
| `place_order` | Place an order using a valid confirmation ID and approval state |
| `track_order` | Retrieve an order belonging to the current user |
| `cancel_order` | Cancel an eligible order belonging to the current user |

The graph's tool executor resolves the current user from the supplied authenticated user ID, opens a database session, and delegates operations to the relevant service. Tool arguments are not treated as proof of authorization: service and executor code verify user, city, order, and confirmation ownership where applicable.

## 5. Order lifecycle and confirmation safeguards

```mermaid
stateDiagram-v2
    [*] --> CartActive
    CartActive --> PreviewCreated: preview_order
    PreviewCreated --> CartActive: preview expires / cart changes
    PreviewCreated --> AwaitingUserApproval: show order snapshot
    AwaitingUserApproval --> CartActive: user rejects or modifies
    AwaitingUserApproval --> PlacementCheck: explicit confirmation in later turn
    PlacementCheck --> AwaitingHighValueApproval: total exceeds ₹2,000
    PlacementCheck --> OrderPlaced: checks pass
    AwaitingHighValueApproval --> OrderPlaced: separate high-value approval
    AwaitingHighValueApproval --> CartActive: approval declined
    OrderPlaced --> [*]
```

The order service enforces the core data-integrity checks:

1. An active cart must exist and contain items.
2. The restaurant must still exist and be open.
3. Cart items must belong to the selected restaurant.
4. Each dish is rechecked against the user's dietary and allergen profile.
5. The calculated total must not exceed the user's saved budget.
6. Preview stores a cart snapshot and creates an order-confirmation record with a five-minute expiry.
7. Placement validates the confirmation UUID and checks that the confirmation belongs to the authenticated user.
8. Orders above ₹2,000 require the high-value confirmation flag.

The LangGraph executor adds conversational safeguards: it requires explicit confirmation state, rejects placement in the same turn as the preview, and checks that the confirmation ID matches the pending ID stored in conversation state. This prevents the model from treating a preview request as permission to place an order immediately.

The confirmation snapshot is important because it binds the approval to the items and total the user reviewed. A changed cart should be previewed again rather than silently reusing an earlier approval.

## 6. Dietary and allergen safety

`is_dish_safe()` is a deterministic backend predicate. It checks the user's diet against the dish's vegetarian classification and Jain-friendly flag, then normalizes allergen names and rejects dishes whose allergen set intersects the user's saved allergen set.

The same safety logic is used when filtering menu and restaurant results and when validating the cart before order preview. This means a dish is not considered safe merely because the model describes it as safe.

This implementation is only as reliable as the underlying catalogue data. It does not independently verify restaurant ingredient declarations, cross-contamination, kitchen practices, or real-world food preparation. Users with severe allergies should not treat a dataset match as a medical or restaurant guarantee.

## 7. Authentication and tenant isolation

Passwords are hashed using PBKDF2-HMAC-SHA256 with a per-password random salt and 310,000 iterations. Successful signup/login returns a signed JWT. Protected API routes resolve the current user from the token.

The MCP HTTP middleware independently requires a bearer token, verifies its signature and expiry, extracts the subject user ID, and stores that identity in a request-scoped `ContextVar`. MCP tools then resolve the corresponding user before accessing data.

User isolation is enforced in application queries and service calls. Conversation lookup includes `user_id`; order tracking and cancellation are scoped to the authenticated user; confirmation records are queried by both confirmation ID and user ID. Never accept a user ID from an untrusted client field as a substitute for the authenticated identity.

## 8. MCP interface

The MCP server is created with the Python MCP SDK's `FastMCP` and exposes a Streamable HTTP application mounted by FastAPI at `/mcp`. Its HTTP middleware validates bearer JWTs before dispatching tool requests. The MCP tools reuse the same domain services as the chat agent, keeping the business operations consistent across interfaces.

MCP tools currently expose restaurant search, menu lookup, cart operations, order preview/placement, tracking, and cancellation. The LangGraph agent additionally defines `clear_cart` as an internal function tool. The MCP server's current public tool definitions do not include `clear_cart`.

## 9. Delivery-time estimate

The order service calculates an approximate ETA by adding the maximum preparation time among cart items to an estimated travel duration. Travel duration uses straight-line Haversine distance between restaurant and delivery coordinates and assumes an average speed of 25 km/h. If the user has not supplied delivery coordinates, the implementation falls back to approximate city-centre coordinates for supported cities.

This is a demonstration estimate, not a live maps, traffic, courier, or restaurant-preparation integration.

## 10. Deployment topology

The deployed application uses three hosted components:

- **Frontend:** Vercel
- **Backend:** Render (FastAPI/Uvicorn)
- **Database:** Supabase PostgreSQL

The frontend receives its API base URL through `VITE_API_URL`. The backend receives its database, OpenAI, and JWT settings through environment variables defined by `app/core/config.py` and documented in `.env.example`.

The current `CORSMiddleware` allowlist in `app/main.py` contains the local Vite development origins. Before using the deployed frontend against the backend from a browser, configure the production frontend origin in the backend CORS allowlist and redeploy.

## 11. Tests and evaluation

The `tests/` directory contains coverage for authentication, cart and order services, commerce flows, guardrails, MCP behaviour, and user/order isolation. The `evals/` directory contains conversational test cases and a runner that records its latest output under `evals/results/`.

Run tests from the repository root:

```bash
pytest -q
```

Run the evaluation suite:

```bash
python -m evals.run_evals
```

A test or evaluation result is a snapshot for the code, model, dataset, and environment used at execution time. Re-run both after relevant changes; do not interpret an old results file as proof that the current commit passes.

## 12. Design boundaries

| Responsibility | Primary owner |
|---|---|
| Natural-language interpretation | OpenAI model |
| Tool selection and conversational loop | LangGraph |
| Request authentication | FastAPI security dependencies / MCP bearer middleware |
| User and conversation ownership | Backend API and database queries |
| Dietary/allergen eligibility | Safety service |
| Cart and order invariants | Cart and order services |
| Confirmation and price/budget checks | Order service plus agent confirmation state |
| Persistent state | PostgreSQL via SQLAlchemy |
| User interface | React frontend |

The design intentionally uses the model for flexible language understanding and the backend for rules that must remain deterministic: authorization, ownership, pricing, safety filtering, budget limits, and irreversible state transitions.
