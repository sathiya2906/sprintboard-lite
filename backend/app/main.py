import os
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="SprintBoard Lite API", version="1.0.0")
ALLOWED_ROLES = {"viewer", "member", "admin"}
STATUSES = ("todo", "in_progress", "done")
WIP_LIMIT = 5


def _db() -> str:
    return os.environ.get("SPRINTBOARD_DB", "./sprintboard.sqlite3")


@contextmanager
def conn_ctx() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(_db(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with conn_ctx() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'todo',
                assignee TEXT NOT NULL DEFAULT 'unassigned'
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_role TEXT NOT NULL,
                action TEXT NOT NULL
            );
            """
        )


init_db()


class TaskIn(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    assignee: str = Field(default="unassigned", max_length=40)


class MoveIn(BaseModel):
    status: str = Field(pattern="^(todo|in_progress|done)$")


def require_role(role: str | None, min_roles: set[str]) -> str:
    r = (role or "viewer").strip().lower()
    if r not in ALLOWED_ROLES or r not in min_roles:
        raise HTTPException(status_code=403, detail="Insufficient role permission")
    return r


@app.get("/health")
def health():
    return {"status": "ok", "service": "sprintboard-lite"}


@app.get("/tasks")
def list_tasks():
    with conn_ctx() as conn:
        rows = [dict(r) for r in conn.execute("SELECT id, title, status, assignee FROM tasks ORDER BY id").fetchall()]
    return {"tasks": rows, "wip_limit": WIP_LIMIT}


@app.post("/tasks", status_code=201)
def create_task(body: TaskIn, x_role: str | None = Header(default="viewer")):
    actor = require_role(x_role, {"member", "admin"})
    with conn_ctx() as conn:
        cur = conn.execute("INSERT INTO tasks(title, status, assignee) VALUES (?, 'todo', ?)", (body.title.strip(), body.assignee.strip()))
        tid = int(cur.lastrowid)
        conn.execute("INSERT INTO audit(actor_role, action) VALUES (?, ?)", (actor, f"created task #{tid}"))
    return {"id": tid, "title": body.title.strip(), "status": "todo", "assignee": body.assignee.strip()}


@app.patch("/tasks/{task_id}/move")
def move_task(task_id: int, body: MoveIn, x_role: str | None = Header(default="viewer")):
    actor = require_role(x_role, {"member", "admin"})
    with conn_ctx() as conn:
        row = conn.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
        if body.status == "in_progress":
            cnt = conn.execute("SELECT COUNT(*) FROM tasks WHERE status = 'in_progress'").fetchone()[0]
            if cnt >= WIP_LIMIT:
                raise HTTPException(status_code=409, detail="WIP limit reached for in_progress")
        conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (body.status, task_id))
        conn.execute("INSERT INTO audit(actor_role, action) VALUES (?, ?)", (actor, f"moved task #{task_id} -> {body.status}"))
    return {"id": task_id, "status": body.status}


@app.get("/audit")
def audit_log(x_role: str | None = Header(default="viewer")):
    require_role(x_role, {"admin"})
    with conn_ctx() as conn:
        rows = [dict(r) for r in conn.execute("SELECT id, actor_role, action FROM audit ORDER BY id DESC LIMIT 50").fetchall()]
    return {"events": rows}
