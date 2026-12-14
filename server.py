#!/usr/bin/env python3
"""Web backend for Todo Manager (Classic Edition).

Complete frontend + backend with zero third-party dependencies:

    python server.py                 # http://127.0.0.1:8000
    python server.py --port 9000 --db other.db

The HTTP layer is a thin wrapper around the same ``TodoService`` the
CLI uses — all business rules and SQLite access stay in ``todo_cli/``.
Every expected failure is returned as JSON: ``{"error": "..."}`` with
400 (validation), 404 (not found), 409 (duplicate) or 500 (database).

REST API
    GET    /api/health
    GET    /api/stats
    POST   /api/seed
    GET    /api/tasks?status=all|pending|completed&category_id=1|none&search=text
    POST   /api/tasks                       {title, description, category_id, priority, due_date}
    GET    /api/tasks/{id}
    PUT    /api/tasks/{id}                  { ...fields to change }
    POST   /api/tasks/{id}/complete  |  /reopen
    DELETE /api/tasks/{id}
    DELETE /api/tasks/completed             (clear completed)
    GET    /api/categories
    POST   /api/categories                  {name}
    GET    /api/categories/{id}
    PUT    /api/categories/{id}             {name}
    DELETE /api/categories/{id}?replacement_id=2   (move its tasks there)
    DELETE /api/categories/{id}?mode=uncategorize  (tasks keep no category)
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from todo_cli import __version__
from todo_cli.database import Database
from todo_cli.errors import (
    DatabaseError,
    DuplicateError,
    NotFoundError,
    TodoError,
    ValidationError,
)
from todo_cli.models import Task
from todo_cli.service import TodoService

ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "web"


# ----------------------------------------------------------------------
# Serializers
# ----------------------------------------------------------------------
def serialize_task(service: TodoService, task: Task) -> dict:
    category_name = None
    if task.category_id is not None:
        try:
            category_name = service.get_category(task.category_id).name
        except NotFoundError:
            category_name = None
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "category_id": task.category_id,
        "category_name": category_name,
        "priority": task.priority.value,
        "due_date": task.due_date,
        "is_done": task.is_done,
        "status": task.status,
        "is_overdue": task.is_overdue,
        "created_at": task.created_at,
        "completed_at": task.completed_at,
    }


def serialize_category(service: TodoService, category) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "created_at": category.created_at,
        "task_count": service.categories.count_tasks(category.id),
    }


def serialize_stats(service: TodoService) -> dict:
    stats = service.stats()
    tasks = service.list_tasks()
    return {
        "total": stats["total"],
        "pending": stats["pending"],
        "completed": stats["completed"],
        "overdue": stats["overdue"],
        "by_category": [
            {"name": name, "count": count} for name, count in stats["by_category"]
        ],
        "by_priority": {
            label: sum(1 for t in tasks if t.priority.value == label)
            for label in ("Low", "Medium", "High")
        },
    }


# ----------------------------------------------------------------------
# HTTP server (holds the service + a lock that serializes DB access)
# ----------------------------------------------------------------------
class TodoWebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, db_path: str) -> None:
        self.lock = threading.Lock()
        self.db = Database(db_path)
        self.service = TodoService(self.db)
        super().__init__(address, TodoHandler)

    def close(self) -> None:
        self.server_close()
        self.db.close()


class TodoHandler(BaseHTTPRequestHandler):
    server_version = f"TodoManager/{__version__}"

    # -- plumbing -------------------------------------------------------
    def log_message(self, fmt, *args):  # concise server log
        print(f"{self.command} {self.path} :: {fmt % args}", file=sys.stderr)

    def _send_json(self, status: int, payload) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ValidationError("Request body must be valid JSON.") from None
        if not isinstance(data, dict):
            raise ValidationError("Request body must be a JSON object.")
        return data

    # -- routing --------------------------------------------------------
    def do_GET(self):
        self._handle()

    def do_HEAD(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def do_PUT(self):
        self._handle()

    def do_PATCH(self):
        self._handle()

    def do_DELETE(self):
        self._handle()

    def _handle(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api" or path.startswith("/api/"):
                with self.server.lock:  # one SQLite connection -> serialize
                    status, payload = self._dispatch_api(parsed)
                self._send_json(status, payload)
            else:
                self._serve_static(path)
        except TodoError as exc:
            self._send_json(self._status_for(exc), {"error": str(exc)})
        except BrokenPipeError:
            pass
        except Exception:  # pragma: no cover - unexpected bug safety net
            traceback.print_exc()
            try:
                self._send_json(500, {"error": "Internal server error."})
            except Exception:
                pass

    @staticmethod
    def _status_for(exc: TodoError) -> int:
        if isinstance(exc, ValidationError):
            return 400
        if isinstance(exc, NotFoundError):
            return 404
        if isinstance(exc, DuplicateError):
            return 409
        if isinstance(exc, DatabaseError):
            return 500
        return 400

    def _serve_static(self, path: str) -> None:
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (STATIC_DIR / relative).resolve()
        if STATIC_DIR not in target.parents and target != STATIC_DIR:
            self._send_json(404, {"error": "Not found."})
            return
        if not target.is_file():
            self._send_json(404, {"error": "Not found."})
            return
        body = target.read_bytes()
        mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    # -- API ------------------------------------------------------------
    def _dispatch_api(self, parsed) -> tuple[int, object]:
        svc: TodoService = self.server.service
        method = self.command
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        segments = [s for s in parsed.path.split("/") if s]  # ['api', ...]
        rest = segments[1:]

        def parse_id(raw: str, label: str) -> int:
            try:
                return int(raw)
            except ValueError:
                raise ValidationError(f"{label} id must be a number.") from None

        # /api/health, /api/stats, /api/seed
        if rest == ["health"] and method in ("GET", "HEAD"):
            return 200, {"status": "ok", "version": __version__}
        if rest == ["stats"] and method in ("GET", "HEAD"):
            return 200, serialize_stats(svc)
        if rest == ["seed"] and method == "POST":
            return 200, {"seeded": svc.seed_demo_data()}

        # /api/tasks/...
        if rest and rest[0] == "tasks":
            return self._tasks(svc, method, rest[1:], query, parse_id)

        # /api/categories/...
        if rest and rest[0] == "categories":
            return self._categories(svc, method, rest[1:], query, parse_id)

        raise NotFoundError("Unknown API route.")

    def _tasks(self, svc, method, tail, query, parse_id):
        if not tail:  # /api/tasks
            if method in ("GET", "HEAD"):
                status = query.get("status", "all")
                search = query.get("search") or None
                raw_cat = query.get("category_id", "")
                if raw_cat == "none":
                    tasks = [t for t in svc.list_tasks(status=status, search=search)
                             if t.category_id is None]
                elif raw_cat:
                    tasks = svc.list_tasks(
                        category_id=parse_id(raw_cat, "Category"),
                        status=status, search=search)
                else:
                    tasks = svc.list_tasks(status=status, search=search)
                return 200, [serialize_task(svc, t) for t in tasks]
            if method == "POST":
                data = self._read_json()
                task = svc.create_task(
                    title=data.get("title", ""),
                    description=data.get("description", "") or "",
                    category_id=data.get("category_id"),
                    priority=data.get("priority", "Medium"),
                    due_date=data.get("due_date"),
                )
                return 201, serialize_task(svc, task)
            raise ValidationError(f"Method {method} not allowed on /api/tasks.")

        if tail == ["completed"] and method == "DELETE":
            return 200, {"deleted": svc.clear_completed()}

        task_id = parse_id(tail[0], "Task")

        if len(tail) == 1:
            if method in ("GET", "HEAD"):
                return 200, serialize_task(svc, svc.get_task(task_id))
            if method in ("PUT", "PATCH"):
                data = self._read_json()
                allowed = {"title", "description", "category_id",
                           "priority", "due_date"}
                changes = {k: v for k, v in data.items() if k in allowed}
                if not changes:
                    raise ValidationError("No task fields supplied to update.")
                return 200, serialize_task(svc, svc.update_task(task_id, **changes))
            if method == "DELETE":
                task = svc.delete_task(task_id)
                return 200, {"deleted": serialize_task(svc, task)}
            raise ValidationError(f"Method {method} not allowed on a task.")

        if len(tail) == 2 and method == "POST":
            if tail[1] == "complete":
                return 200, serialize_task(svc, svc.complete_task(task_id))
            if tail[1] == "reopen":
                return 200, serialize_task(svc, svc.reopen_task(task_id))
            if tail[1] == "toggle":
                task = svc.get_task(task_id)
                task = svc.reopen_task(task_id) if task.is_done \
                    else svc.complete_task(task_id)
                return 200, serialize_task(svc, task)

        raise NotFoundError("Unknown task route.")

    def _categories(self, svc, method, tail, query, parse_id):
        if not tail:  # /api/categories
            if method in ("GET", "HEAD"):
                return 200, [serialize_category(svc, c)
                             for c in svc.list_categories()]
            if method == "POST":
                data = self._read_json()
                category = svc.create_category(data.get("name", ""))
                return 201, serialize_category(svc, category)
            raise ValidationError(f"Method {method} not allowed on /api/categories.")

        category_id = parse_id(tail[0], "Category")
        if len(tail) != 1:
            raise NotFoundError("Unknown category route.")

        if method in ("GET", "HEAD"):
            return 200, serialize_category(svc, svc.get_category(category_id))
        if method in ("PUT", "PATCH"):
            data = self._read_json()
            category = svc.rename_category(category_id, data.get("name", ""))
            return 200, serialize_category(svc, category)
        if method == "DELETE":
            category = svc.get_category(category_id)
            if "replacement_id" in query:
                raw = query["replacement_id"]
                replacement = None if raw in ("", "null", "none") \
                    else parse_id(raw, "Replacement category")
            elif query.get("mode") == "uncategorize":
                replacement = None
            elif svc.categories.count_tasks(category_id) == 0:
                replacement = None
            else:
                raise ValidationError(
                    f"Category '{category.name}' still has tasks. Pass "
                    "?replacement_id=<id> or ?mode=uncategorize.")
            svc.delete_category(category_id, replacement_id=replacement)
            return 200, {"deleted": category_id}
        raise ValidationError(f"Method {method} not allowed on a category.")


# ----------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Todo Manager (Classic Edition) - web server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="todo.db", help="SQLite file (default: todo.db)")
    args = parser.parse_args(argv)

    server = TodoWebServer((args.host, args.port), args.db)
    border = "+" + "=" * 64 + "+"
    print(border)
    print("|  TODO MANAGER -- CLASSIC EDITION (WEB)".ljust(66) + "|")
    print(f"|  Open: http://{args.host}:{args.port}".ljust(66) + "|")
    print(f"|  Database: {args.db}   API: /api/tasks, /api/categories".ljust(66) + "|")
    print(border)
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nGoodbye! Stay organized.")
    finally:
        server.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
