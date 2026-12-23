# SprintBoard Lite

A full-stack role-based Kanban sprint board combining a **FastAPI + SQLite** backend (`viewer` / `member` / `admin` RBAC, WIP column limits, and immutable audit log) with an **Evergreen Paper** frontend view.

## Problem & Motivation
Teams need strict guardrails around sprint workflow states so read-only viewers cannot mutate tasks, `in_progress` columns do not become overloaded bottlenecks, and administrators can trace every state change.

## RBAC & Workflow Flowchart
```mermaid
flowchart TD
  A["HTTP Request + X-Role Header"] --> B{"require_role()"}
  B -->|viewer on write| C["HTTP 403 Forbidden"]
  B -->|member/admin create| D["INSERT Task (status: todo)"]
  D --> E["Append Audit Log Entry"]
  B -->|member/admin move| F{"Target == in_progress?"}
  F -->|Yes & count >= WIP 5| G["HTTP 409 Conflict (WIP Limit)"]
  F -->|Allowed| H["UPDATE Task Status & Audit"]
  B -->|admin GET /audit| I["Return Latest 50 Audit Events"]
  B -->|non-admin GET /audit| C
```

## Key Features
- **3-Tier RBAC:** Enforces `viewer` (read-only), `member` (create/move tasks), and `admin` (full access + audit trail).
- **WIP Limit Guard:** Enforces a strict maximum of `5` tasks in `in_progress` to prevent context-switching overload.
- **Audit Trail:** Records actor role and action description on every task creation and column move.
- **Evergreen Paper UI:** Clean three-column board layout under `frontend/index.html`.

## Setup & Tests
```bash
cd backend
pip install -r requirements.txt
python -m pytest -v
uvicorn app.main:app --reload
```

## License
MIT License — Copyright (c) 2026 Sathiyapriya S.
