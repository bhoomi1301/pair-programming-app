# Pair Programming – Full Stack Prototype

A simplified real-time pair-programming system built with **FastAPI + WebSockets** on the backend and **React + TypeScript + Vite + CodeMirror** on the frontend.

Two users can:
- Create or join a room by ID
- Edit code in a shared editor
- See each other’s changes in real time (last‑write‑wins)

Includes a mocked AI autocomplete backend endpoint (not currently wired into the UI).

- Backend: Python, FastAPI, WebSockets, SQLAlchemy
- Frontend: React, Vite, TypeScript, CodeMirror
- Persistence: Postgres (via `DATABASE_URL`) or SQLite fallback

OpenAPI docs are available at `/docs` when the server is running.


## Features
- Create and join rooms (UUID room IDs)
- Real-time collaborative editing via WebSocket
- Last-write-wins state persisted to database per room
- Mocked AI autocomplete endpoint
- Configurable CORS and database via .env


## Project Structure
```
.
├── backend/
│   ├── app.py                 # FastAPI app setup, REST + WebSocket endpoints
│   ├── config.py              # Centralized environment configuration
│   ├── routers/
│   │   ├── rooms.py           # REST endpoints for rooms & autocomplete (legacy)
│   │   └── autocomplete.py    # New autocomplete router (not wired to UI yet)
│   ├── services/
│   │   └── db.py              # Simple SQLAlchemy Room model + DB helpers
│   ├── ws_manager/
│   │   └── manager.py         # Connection manager per room (WebSockets)
│   └── database.py            # Legacy DB utilities (used for health checks)
│
├── frontend/
│   ├── src/
│   │   ├── main.tsx           # React entry (wraps App + Redux)
│   │   ├── App.tsx            # Router + shell layout
│   │   ├── pages/
│   │   │   ├── Home.tsx       # Create / join room UI
│   │   │   └── Room.tsx       # Real‑time collaborative CodeMirror editor
│   │   └── components/
│   │       └── CodeEditor.tsx # CodeMirror wrapper (Python + Dracula theme)
│   ├── vite.config.ts         # Vite + React config
│   ├── tsconfig.*.json        # TypeScript configs
│   └── .env                   # Vite envs (VITE_API_URL, VITE_WS_URL, ...)
├── requirements.txt           # Python deps
├── README.md                  # This file
└── .env.example               # Example env file (to be created)
```


## Getting Started

### 1) Prerequisites
- Python 3.10+
- pip
- (Optional) Docker / Docker Compose


### 2) Installation (Local – Backend)
1. Create and activate a virtual environment (recommended)
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a .env (optional) in project root (see .env section below). Without it, the app uses SQLite (./data.db) and allows all CORS.

4. Run the server:
   ```bash
   uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
   ```

5. Visit:
   - Health: http://localhost:8000/health
   - API docs: http://localhost:8000/docs


### 3) Running with Docker (Optional)
A Dockerfile and docker-compose.yml can be added to simplify running Postgres + backend together. If you prefer Docker, set DATABASE_URL to the Postgres service connection string in your environment or compose file. Example connection string:
```
postgresql+psycopg2://postgres:postgres@postgres:5432/pairdb
```


## Configuration (.env)
Copy .env.example to .env and adjust values as needed.

- APP_NAME=Pair Programming - Backend Prototype
- APP_VERSION=0.1.0
- ENV=development
- DATABASE_URL=sqlite:///./data.db
- CORS_ORIGINS=http://localhost:3000,http://localhost:5173

Notes:
- If using SQLite, the app will create ./data.db automatically.
- For Postgres, ensure the database exists and the user has appropriate permissions.


## Backend API Reference

### POST /api/v1/rooms/rooms
Creates a new room.

Response:
```json
{
  "roomId": "<uuid>"
}
```


### POST /api/v1/autocomplete
Mocked AI-style autocomplete suggestion.

Request body:
```json
{
  "code": "...",
  "cursorPosition": 42,
  "language": "python"
}
```

Response body:
```json
{
  "suggestion": "print()",
  "replaceStart": 40,
  "replaceEnd": 42
}
```

Simple rule-based suggestions:
- token starts with "pr" → "print()"
- token equals "def" → "def function_name():\n    pass"
- token ends with "_" → "<token>value"
- default → "pass"


## WebSocket Protocol
Endpoint: `ws://<host>:8000/ws/{roomId}`

Messages:
- Upon connect, server sends current room state:
  ```json
  { "type": "init", "code": "..." }
  ```
- Client sends code updates:
  ```json
  { "type": "code_update", "code": "..." }
  ```
- Server broadcasts updates to other clients in the same room:
  ```json
  { "type": "code_update", "code": "..." }
  ```

Persistence:
- The latest code for each room is stored in the database. Strategy is last-write-wins.


## Frontend Overview

The frontend is a minimal React + Vite app that talks to the FastAPI backend.

### Environment

`frontend/.env` (for Vite):

```env
VITE_API_URL=http://localhost:8000      # base REST API URL (no trailing slash)
VITE_WS_URL=ws://localhost:8000        # base WS URL (scheme and host only)
VITE_ENABLE_MOCK_AUTOCOMPLETE=true     # (reserved for future use)
```

### Pages

- **Home.tsx**
  - Lets a user:
    - **Create a new room** (POST `${VITE_API_URL}/api/v1/rooms/rooms`).
    - **Join an existing room** by entering a room ID.
  - On success, navigates to `/room/:roomId`.

- **Room.tsx**
  - Reads `roomId` from the URL.
  - Ensures the room exists by POSTing
    `${VITE_API_URL}/api/v1/rooms/rooms` with `{ roomId }` (safe if it already exists).
  - Opens a WebSocket to
    `${VITE_WS_URL.replace(/\/$/, '')}/ws/:roomId`.
  - Handles messages:
    - `init` → sets initial code from server.
    - `code_update` → replaces local code (last‑write‑wins).
  - Uses `CodeEditor` (CodeMirror) as the editing surface.

- **CodeEditor.tsx**
  - Thin wrapper around `@uiw/react-codemirror`.
  - Uses Python language support (`@codemirror/lang-python`) and a Dracula theme.
  - Accepts `code`, `onChange`, `readOnly`, and `height` props.

### Real-Time Collaboration (What’s Implemented)

- Two browser windows (or users) that are on the **same** `/room/:roomId`:
  - Connect to the same WebSocket room on the backend.
  - When one user types, the other sees the updated code.
  - Sync model is **last‑write‑wins** (full document broadcast).

- The backend persists the latest code for each room in the database
  (`backend/services/db.py`), but the protocol itself would also work with
  purely in-memory state.

> Note: Remote cursor/selection indicators (showing exactly where the
> other user’s caret is) are **not implemented yet**. Only shared code
> state is synced.


## Architecture & Design Choices
- FastAPI with a clean separation:
  - Routers for REST endpoints
  - WebSocket connection manager per room
  - Services layer for DB access with SQLAlchemy
- In-memory connection tracking; database persists the code state per room.
- CORS is configurable via env; default allows all for prototype simplicity.
- Mock autocomplete to satisfy API shape and integration point.


## Limitations
- No authentication or authorization; rooms are identified by UUID only.
- In-memory WebSocket manager is not distributed; won’t scale horizontally without a pub/sub layer (e.g., Redis) or sticky sessions.
- Conflict resolution is simplistic (last-write-wins); no OT/CRDT implementation.
- Autocomplete is mocked and not context-aware.


## Future Improvements
- Add Redis pub/sub for distributed WebSocket broadcasting and presence.
- Implement OT/CRDT for robust concurrent editing.
- Enhance autocomplete with real AI or better heuristics.
- Add basic presence indicators, cursor/selection sharing, and typing status.
- Add metrics and structured logging.
- Production-ready Dockerfiles and docker-compose with Postgres + backend.
- Unit/integration tests for routers and WebSocket flow.


## Quick Test (Manual – Backend Only)
- Create a room: `POST /api/v1/rooms/rooms`
- Copy the `roomId` from the response
- Open two WebSocket clients (e.g., a WS test tool) to
  `ws://localhost:8000/ws/<roomId>`
- Send a `code_update` message from one client and observe it on the other.
- Test autocomplete with `POST /api/v1/autocomplete` using the example body above.


## End‑to‑End Test (Frontend + Backend)

1. **Start backend** (from project root):
   ```bash
   # with virtualenv activated
   uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
   ```

2. **Start frontend** (from `frontend/`):
   ```bash
   npm install   # first time only
   npm run dev
   ```

3. Open the Vite dev URL in **two windows**
   (e.g. Chrome normal + Incognito), such as `http://localhost:5173`.

4. In window A:
   - Click **Create New Room**.
   - You are redirected to `/room/<roomId>`.
   - Copy just the `<roomId>` from the URL.

5. In window B:
   - On the home page, paste the same `<roomId>` in the input.
   - Click **Join Room**.

6. Both windows are now on the same room URL.
   - Type in the editor in window A → changes appear in window B.
   - Type in window B → changes appear in window A.

This verifies:
- REST integration (`/api/v1/rooms/rooms` for room creation / ensuring room exists)
- WebSocket integration (`/ws/{roomId}`)
- Real‑time collaborative editing behavior in the browser.
