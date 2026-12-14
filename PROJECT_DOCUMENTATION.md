# Todo Manager — Classic Edition

## Complete Project Documentation

| Item | Detail |
|---|---|
| **Project name** | Todo Manager — Classic Edition |
| **Version** | 1.0.0 |
| **Type** | Full-stack application — command-line interface **and** website sharing one engine |
| **Backend** | Python (standard library only), REST API over `http.server`, SQLite |
| **Frontend** | HTML5, CSS3, vanilla JavaScript (`fetch` API) |
| **Database** | SQLite file `todo.db` (WAL mode, foreign keys enforced) |
| **Dependencies to install** | None — Python 3.10+ only (developed and tested on Python 3.13) |
| **Default web address** | http://127.0.0.1:8000 |

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem and Objectives](#2-problem-and-objectives)
3. [Features](#3-features)
4. [Technology Stack](#4-technology-stack)
5. [System Architecture](#5-system-architecture)
6. [Project Structure](#6-project-structure)
7. [Database Design](#7-database-design)
8. [Module and Class Reference](#8-module-and-class-reference)
9. [Web API Documentation](#9-web-api-documentation)
10. [Frontend Documentation](#10-frontend-documentation)
11. [CLI Documentation](#11-cli-documentation)
12. [Error Handling and Validation](#12-error-handling-and-validation)
13. [Security Considerations](#13-security-considerations)
14. [Installation and Running](#14-installation-and-running)
15. [Testing](#15-testing)
16. [Sample Workflows](#16-sample-workflows)
17. [Limitations and Future Scope](#17-limitations-and-future-scope)
18. [Troubleshooting / FAQ](#18-troubleshooting--faq)
19. [Conclusion](#19-conclusion)

---

## 1. Executive Summary

Todo Manager is a task-management application that stores **tasks** and
**categories** in a local **SQLite** database. It is built around a single
class-based Python engine (models → repositories → service) that is exposed
through **two front-ends**:

1. a **classic terminal CLI** — interactive numbered menus and scriptable
   commands, styled like a retro DOS-era application; and
2. a **complete website** — a classic navy-and-gold "ledger" web UI backed by
   a zero-dependency REST API in Python.

Because both front-ends share the same service layer and the same `todo.db`
file, any change made in one is immediately visible in the other.

The project demonstrates, end to end: object-oriented design (dataclasses,
repository pattern, service layer), relational database design with foreign
keys, layered error handling, full CRUD for two entities, a JSON REST API,
and a responsive hand-written frontend — with **no third-party packages**.

## 2. Problem and Objectives

Personal and study/work tasks are usually scattered across sticky notes and
multiple apps. This project solves that with one organised, local-first tool:

- maintain tasks with a title, notes, category, priority and due date;
- organise tasks into named categories (e.g. *Work*, *Personal*);
- see at a glance what is pending, completed or overdue;
- keep all data in a single portable SQLite file that needs no server process
  or account.

**Objectives**

| # | Objective | Achieved |
|---|---|---|
| 1 | Full CRUD for tasks and categories | ✅ |
| 2 | SQLite persistence with referential integrity | ✅ (foreign keys + WAL) |
| 3 | Clean class-based, layered architecture | ✅ (models / repositories / service / UI) |
| 4 | Graceful, user-facing error handling at every layer | ✅ |
| 5 | Classic terminal front-end for the CLI | ✅ (banner, ASCII tables, menus) |
| 6 | Complete website: frontend **and** backend | ✅ (HTML/CSS/JS + REST API) |
| 7 | Automated tests covering logic and HTTP API | ✅ (21 tests) |

**Out of scope (by design):** user accounts/login, cloud sync, notifications,
and multi-device support. The app is single-user and local-first (see
[Section 17](#17-limitations-and-future-scope)).

## 3. Features

### 3.1 Tasks

- Create tasks with title (required), description, category, priority
  (Low / Medium / High) and an optional due date (`YYYY-MM-DD`).
- List tasks, filtered by **status** (all / pending / completed),
  **category**, or free-text **search** (title + description).
- View full task details, including created/completed timestamps.
- Edit any field; mark complete (records a completion timestamp) or reopen.
- Delete a single task (with confirmation) or clear all completed tasks.
- Overdue detection: pending tasks whose due date is before today are
  flagged (red `OVERDUE` stamp on the web, `OVERDUE!` in the CLI).

### 3.2 Categories

- Create, list (with per-category task counts), rename and delete categories.
- Category names are **unique, case-insensitively** (`Work` = `work`).
- Deleting a category that still holds tasks requires an explicit decision:
  move those tasks to another category, or leave them uncategorized. The
  backend refuses the delete until that decision is supplied.

### 3.3 Statistics

Total, pending, completed and overdue counts, open tasks per priority, and
per-category task counts — shown in both front-ends.

### 3.4 Demo data

A one-click seed inserts `Work` and `Personal` categories with four sample
tasks, but only into an empty database (safe to press repeatedly).

## 4. Technology Stack

| Layer | Technology | Why |
|---|---|---|
| Language | Python 3.10+ | Readable classes/dataclasses; tested on 3.13 |
| Database | SQLite 3 (built into Python) | Zero-admin, single-file, transactional |
| CLI front-end | Custom terminal UI (`todo_cli/ui.py`) | Classic menus/tables, ANSI colour, ASCII-safe |
| Web backend | `http.server.ThreadingHTTPServer` (stdlib) | Real REST API with **no pip installs** |
| Web frontend | HTML5 + CSS3 + vanilla JS | No build step, no framework lock-in, works offline |
| Testing | `unittest` (stdlib) | Unit tests (service) + live HTTP tests (API) |

## 5. System Architecture

Data flows in one direction through clearly separated layers. The UI layers
know nothing about SQL; the repositories know nothing about terminals or HTTP.

```
┌──────────────────────────── Front-ends ────────────────────────────┐
│  Classic CLI (main.py)          Website (web/)                     │
│  interactive menus + argparse   index.html + style.css + app.js    │
└───────┬──────────────────────────────────┬─────────────────────────┘
        │ method calls                     │ HTTP / JSON (fetch)
        ▼                                  ▼
┌───────────────┐              ┌───────────────────────┐
│  ClassicUI    │              │  server.py            │
│  (todo_cli/ui)│              │  TodoHandler → routes │
└───────┬───────┘              │  TodoWebServer (+lock)│
        └──────────┬───────────┴───────────┬───────────┘
                   ▼                       ▼
            ┌─────────────────────────────────────┐
            │  TodoService  (todo_cli/service.py) │
            │  business rules: unique names,      │
            │  category-deletion policy, stamps   │
            └──────────────────┬──────────────────┘
                               ▼
            ┌─────────────────────────────────────┐
            │  Repositories (todo_cli/repositories)│
            │  CategoryRepository · TaskRepository │
            │  — all SQL lives here —              │
            └──────────────────┬──────────────────┘
                               ▼
            ┌─────────────────────────────────────┐
            │  Models (todo_cli/models.py)         │
            │  Task · Category · Priority          │
            │  validation in __post_init__         │
            └──────────────────┬──────────────────┘
                               ▼
            ┌─────────────────────────────────────┐
            │  Database (todo_cli/database.py)     │
            │  SQLite: todo.db · FK ON · WAL mode  │
            └─────────────────────────────────────┘
```

**Layer responsibilities**

| Layer | Classes | Responsibility |
|---|---|---|
| Models | `Task`, `Category`, `Priority` | Data + validation; an invalid object cannot exist |
| Database | `Database` | One connection, schema creation, pragmas |
| Repositories | `TaskRepository`, `CategoryRepository` | All SQL; translate `sqlite3` errors |
| Service | `TodoService` | Business rules shared by CLI and web |
| CLI UI | `ClassicUI`, `Style` | Menus, prompts, ASCII tables, ANSI colours |
| Web backend | `TodoWebServer`, `TodoHandler` | Routing, JSON, static files, status codes |
| Web frontend | `web/app.js` etc. | Rendering, filters, dialogs, toasts |

## 6. Project Structure

```
Default Project/
├── main.py                     CLI entry point (interactive menu + commands)
├── server.py                   Web backend entry point (REST API + static files)
├── PROJECT_DOCUMENTATION.md    ← this document
├── README.md                   Quick-start guide
├── todo.db                     SQLite database (created on first run)
├── web/                        Website frontend
│   ├── index.html              Page structure, dialogs
│   ├── style.css               Classic navy/gold ledger styling
│   └── app.js                  Application logic (fetch → API, rendering)
├── todo_cli/                   Shared engine (used by CLI and website)
│   ├── __init__.py             Package version
│   ├── errors.py               TodoError exception hierarchy
│   ├── models.py               Task, Category, Priority (validated dataclasses)
│   ├── database.py             Database (connection + schema)
│   ├── repositories.py         CategoryRepository, TaskRepository (all SQL)
│   ├── service.py              TodoService (business rules)
│   ├── ui.py                   ClassicUI (terminal front-end)
│   └── style.py                Style (ANSI classic theme)
└── tests/
    ├── test_todo.py            Unit tests: models, CRUD, deletion rules
    └── test_api.py             HTTP tests: boots the real server, calls the API
```

## 7. Database Design

Two tables with a one-to-many relationship: one category has many tasks;
a task may have no category.

```
categories                          tasks
┌──────────────────────────┐       ┌────────────────────────────────────────┐
│ id          INTEGER PK   │◄──────│ category_id  INTEGER FK (nullable)     │
│ name        TEXT UNIQUE  │       │ id           INTEGER PK                │
│ created_at  TEXT         │       │ title        TEXT NOT NULL             │
└──────────────────────────┘       │ description  TEXT                      │
                                   │ priority     TEXT CHECK (Low/Med/High) │
                                   │ due_date     TEXT (YYYY-MM-DD)         │
                                   │ is_done      INTEGER 0/1               │
                                   │ created_at   TEXT                      │
                                   │ completed_at TEXT (nullable)           │
                                   └────────────────────────────────────────┘
```

**Schema (created automatically on startup — `CREATE TABLE IF NOT EXISTS`)**

```sql
CREATE TABLE categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    category_id  INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    priority     TEXT NOT NULL DEFAULT 'Medium'
                 CHECK (priority IN ('Low', 'Medium', 'High')),
    due_date     TEXT,
    is_done      INTEGER NOT NULL DEFAULT 0 CHECK (is_done IN (0, 1)),
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    completed_at TEXT
);
CREATE INDEX idx_tasks_category ON tasks(category_id);
CREATE INDEX idx_tasks_done     ON tasks(is_done);
```

**Key design points**

- `category_id … ON DELETE SET NULL` — a second safety net under the service
  layer's explicit move/uncategorize policy.
- `UNIQUE COLLATE NOCASE` — category names are unique regardless of case.
- Dates are stored as ISO text (`YYYY-MM-DD`, timestamps `YYYY-MM-DD HH:MM:SS`),
  which sorts correctly and is human-readable in SQLite.
- Connection settings: `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`
  (better concurrency; creates `-wal`/`-shm` sidecar files next to `todo.db`).
- Ordering for task lists: pending first, then High → Medium → Low priority,
  then earliest due date, then id.

## 8. Module and Class Reference

### 8.1 `todo_cli/errors.py` — exception hierarchy

| Exception | HTTP status | Meaning |
|---|---|---|
| `TodoError` | — | Base class for all expected, user-facing errors |
| `ValidationError` | 400 | Empty title, malformed date, unknown priority/field… |
| `NotFoundError` | 404 | Task/category id does not exist |
| `DuplicateError` | 409 | Category name already taken |
| `DatabaseError` | 500 | SQLite itself failed (locked file, bad path…) |

### 8.2 `todo_cli/models.py` — validated dataclasses

- **`Category`** — `id`, `name` (required, ≤ 40 chars), `created_at`.
- **`Task`** — `id`, `title` (required, ≤ 120 chars), `description`
  (≤ 500 chars), `category_id`, `priority`, `due_date`, `is_done`,
  `created_at`, `completed_at`; properties `status`
  (`Pending`/`Completed`) and `is_overdue`.
- **`Priority`** — `Enum` (`Low`, `Medium`, `High`) with
  `Priority.from_user()` accepting free-form input (`"h"`, `"HIGH"`, `"med"`…).
- Validation runs in `__post_init__`, so invalid objects can never be built;
  `from_row()` reconstructs objects from SQLite rows.

### 8.3 `todo_cli/database.py` — `Database`

Owns the single SQLite connection: creates parent folders if needed, enables
foreign keys and WAL mode, creates the schema, and supports use as a context
manager (`with Database("todo.db") as db:`). The connection is opened with
`check_same_thread=False` because the web server uses worker threads — access
is serialised by the server's lock (Section 9).

### 8.4 `todo_cli/repositories.py` — all SQL

- **`CategoryRepository`** — `create`, `get_by_id`, `get_by_name`, `list_all`,
  `update`, `delete`, `count_tasks`.
- **`TaskRepository`** — `create`, `get_by_id`,
  `list_all(category_id, status, search)`, `update`, `delete`,
  `delete_completed`, `count`.

Raw `sqlite3` errors are translated: UNIQUE violations → `DuplicateError`,
foreign-key violations → `NotFoundError`, everything else → `DatabaseError`.
Every query uses bound parameters (`?`), never string formatting.

### 8.5 `todo_cli/service.py` — `TodoService` (business rules)

The single API both front-ends call: `create_category`, `rename_category`,
`delete_category(category_id, replacement_id=…)`, `create_task`,
`list_tasks`, `get_task`, `update_task`, `complete_task`, `reopen_task`,
`delete_task`, `clear_completed`, `stats`, `seed_demo_data`.

Notable rules:

- A module-level `UNSET` sentinel distinguishes *"caller gave no decision"*
  from *"leave tasks uncategorized"* (`None`) in `delete_category`.
- `update_task` applies only the supplied fields and re-validates the whole
  task; unknown field names are rejected.
- Completing sets `completed_at`; reopening clears it.

### 8.6 `todo_cli/ui.py` + `style.py` — classic terminal front-end

`ClassicUI` renders the banner and statistics box, the main menu
(1 View · 2 Add · 3 Details · 4 Edit · 5 Complete/Reopen · 6 Delete ·
7 Categories · 8 Statistics · 9 Seed · 10 Clear Completed · 0 Exit), the
categories submenu, and classic `+---+` / `+===+` ASCII tables. `Style`
applies ANSI colours (navy banner, cyan borders, amber prompts) and disables
them automatically when output is not a TTY, when `NO_COLOR` is set, or with
`--no-color`. All `TodoError`s are caught and shown as `[ERROR] …` boxes;
Ctrl-C/EOF exits cleanly.

### 8.7 `server.py` — web backend classes

- **`TodoWebServer(ThreadingHTTPServer)`** — holds the `Database`,
  `TodoService` and a `threading.Lock` that serialises requests (SQLite is
  safest with one writer at a time; throughput is irrelevant at this scale).
- **`TodoHandler(BaseHTTPRequestHandler)`** — routing for `/api/…` and static
  files from `web/`; request-body JSON parsing; serializers
  (`serialize_task`, `serialize_category`, `serialize_stats`); mapping of
  `TodoError` → HTTP status codes.

## 9. Web API Documentation

**Base URL:** `http://127.0.0.1:8000` · **Format:** JSON in/out · **Auth:** none (local, single-user app)

**Error format (all endpoints):**

```json
{ "error": "Task #999 does not exist." }
```

| Status | When |
|---|---|
| 200 / 201 | OK / created |
| 400 | Validation failed (also: deleting an in-use category without a decision) |
| 404 | Unknown route, or that task/category id does not exist |
| 409 | Duplicate category name |
| 500 | Database error |

### 9.1 Tasks

| Method & path | Description |
|---|---|
| `GET /api/tasks?status=all\|pending\|completed&category_id=1\|none&search=text` | List/filter tasks. `category_id=none` returns uncategorized tasks. |
| `POST /api/tasks` | Create. Body below. Returns `201`. |
| `GET /api/tasks/{id}` | One task, or `404`. |
| `PUT` / `PATCH /api/tasks/{id}` | Update only the fields sent. |
| `POST /api/tasks/{id}/complete` · `/reopen` · `/toggle` | Completion state changes. |
| `DELETE /api/tasks/{id}` | Delete one task. |
| `DELETE /api/tasks/completed` | Delete all completed tasks → `{"deleted": n}`. |

Create/update body (all except `title` optional):

```json
{ "title": "Write report", "description": "Q3 numbers",
  "category_id": 1, "priority": "High", "due_date": "2026-12-31" }
```

Task object returned by the API:

```json
{ "id": 5, "title": "Book flights", "description": "",
  "category_id": 3, "category_name": "Travel", "priority": "High",
  "due_date": "2026-12-20", "is_done": false, "status": "Pending",
  "is_overdue": false, "created_at": "2026-12-14 09:30:00",
  "completed_at": null }
```

### 9.2 Categories

| Method & path | Description |
|---|---|
| `GET /api/categories` | All categories with `task_count`. |
| `POST /api/categories` | Body `{"name": "Work"}` → `201`, or `409` if the name exists. |
| `GET /api/categories/{id}` | One category. |
| `PUT /api/categories/{id}` | Rename: `{"name": "Job"}`. |
| `DELETE /api/categories/{id}?replacement_id=2` | Move its tasks to category 2, then delete. |
| `DELETE /api/categories/{id}?mode=uncategorize` | Delete; its tasks keep no category. |

Deleting an in-use category **without** either parameter returns `400`
explaining the choice — this is what powers the website's delete dialog.

```json
{ "id": 1, "name": "Work", "created_at": "2026-12-14 09:15:00", "task_count": 2 }
```

### 9.3 Utility endpoints

| Method & path | Response |
|---|---|
| `GET /api/health` | `{"status": "ok", "version": "1.0.0"}` |
| `GET /api/stats` | `{"total":…, "pending":…, "completed":…, "overdue":…, "by_category":[{"name","count"}], "by_priority":{"Low":…,"Medium":…,"High":…}}` |
| `POST /api/seed` | `{"seeded": true}` — or `false` if the database was not empty |

Static site: `GET /` serves `web/index.html`; `/style.css` and `/app.js` are
served from the same `web/` folder (paths outside it are rejected with 404).

## 10. Frontend Documentation

Single-page app in `web/` — no framework, no build step.

- **Layout:** navy banner with gold double rule → statistics strip →
  two-column layout (Categories sidebar + main column) that stacks on narrow
  screens (breakpoints at 860px and 560px).
- **Classic styling:** cream "ledger paper" background with faint ruled
  lines, serif display headings (Georgia), monospace figures/labels
  (Courier New), double-border panels with hard offset shadows, stamp-style
  `OVERDUE` badges, and colour-coded priority badges.
- **State (`app.js`):** current status tab, category filter (`""` / `"none"` /
  id), search text, plus cached categories/stats. Every mutation ends with a
  `loadAll()` refresh: categories → filtered tasks → stats.
- **Dialogs:** native `<dialog>` elements for Edit Task, Rename Category,
  Delete Category (with "move tasks to…" dropdown or "leave uncategorized")
  and a generic promise-based confirmation dialog.
- **Safety:** all user text is inserted with `textContent` (never
  `innerHTML`), so task titles cannot inject markup. Server error messages
  are shown as `[ERROR]` toasts; successes as `[OK]` toasts.

## 11. CLI Documentation

Interactive (no arguments): `python main.py` opens the classic menu.
Scriptable commands (all accept the global `--db` and `--no-color` options,
which go **before** the subcommand):

```bash
python main.py seed
python main.py add-category Work
python main.py add-task "Write report" --category 1 --priority High --due 2026-12-31
python main.py list-tasks --status pending        # --category ID, --search text also available
python main.py show-task 1
python main.py edit-task 1 --title "Write final report"   # only given fields change
python main.py complete 1                          # or: reopen 1
python main.py delete-task 1 --yes                 # --yes skips confirmation
python main.py clear-completed
python main.py list-categories
python main.py rename-category 1 Job
python main.py delete-category 1 --move-to 2       # or --uncategorize
python main.py stats
```

Expected problems (unknown id, duplicate name, bad date…) print `[ERROR] …`
to stderr and exit with code **1** — never a traceback.

## 12. Error Handling and Validation

| Layer | What is checked | Failure becomes |
|---|---|---|
| Models | Empty/over-long title or name, bad priority, malformed/impossible due date, bad category id | `ValidationError` (400) |
| Repositories | UNIQUE / FK violations, other SQLite errors | `DuplicateError` (409) / `NotFoundError` (404) / `DatabaseError` (500) |
| Service | Duplicate category (case-insensitive), deleting an in-use category without a decision, replacing a category with itself, unknown update fields, missing category/task | Domain `TodoError`s |
| Web layer | Malformed JSON body, non-numeric ids, unknown routes, path-traversal outside `web/` | 400 / 404 JSON |
| CLI & web UI | Any `TodoError` | Friendly `[ERROR]` message; session continues (CLI) or toast (web) |

## 13. Security Considerations

- **SQL injection:** every query uses bound parameters; no string-built SQL
  with user data.
- **XSS:** the frontend renders with `textContent` throughout.
- **Path traversal:** static-file serving resolves the target path and
  rejects anything outside the `web/` directory.
- **Malformed input:** non-JSON bodies and non-object JSON are rejected
  with 400; ids are parsed as integers before use.
- **Known limitation:** there is no authentication — the server is intended
  for a single local user (`--host 127.0.0.1` by default). Do not expose it
  directly to a network without adding auth/TLS (Section 17).

## 14. Installation and Running

**Prerequisite:** Python 3.10 or newer (`python --version`). Nothing to
`pip install`.

```powershell
# 1. Go to the project folder (Windows PowerShell; File Explorer → address
#    bar → type: powershell → Enter also works)
cd "C:\Users\NAVEEN RAJ SS\OneDrive\Documents\Default Project"

# 2a. Website — then open http://127.0.0.1:8000 in a browser
python server.py

# 2b. …or the classic terminal UI
python main.py

# Useful options
python server.py --port 9000 --db mytasks.db
python main.py --db mytasks.db seed
```

Stop either program with `Ctrl+C`. The database file (`todo.db`, plus WAL
sidecars) is created automatically on first run; the website's **Seed Demo
Data** button (or `python main.py seed`) loads sample data into an empty
database. The CLI, website and tests all default to the same `todo.db`.

## 15. Testing

```bash
python -m unittest discover -s tests -v
```

**Result: 21 tests, all passing** (verified on Python 3.13).

- `tests/test_todo.py` (17 tests) — model validation; category CRUD incl.
  case-insensitive duplicates; task CRUD, completion timestamps, filters,
  clear-completed; category-deletion rules (blocked → move → uncategorize);
  stats and idempotent seeding. Each test uses a fresh temporary database.
- `tests/test_api.py` (4 tests) — boots the real `TodoWebServer` on an
  ephemeral port and exercises it over HTTP: health + static index,
  full task/category lifecycle (201/200/400/404/409 paths), validation
  errors, seed + stats shapes.
- The website was additionally verified manually in a browser: page load,
  and adding a task through the UI form, confirmed persisted via the API,
  with no console errors.

## 16. Sample Workflows

**On the website:** open http://127.0.0.1:8000 → click **Seed Demo Data**
(optional) → fill in *Add a Task* and press **+ Add Task** → tick a task's
checkbox to complete it (watch the statistics strip change) → filter with
the Pending tab or the search box → in the sidebar, add a category, or press
its ✕ and choose where its tasks should go.

**In the terminal:**

```bash
python main.py
#  9  → seed demo data        2  → add a task (answer the prompts)
#  1  → view tasks            7  → manage categories, 0 → back
#  5  → complete/reopen       8  → statistics          0  → exit
```

## 17. Limitations and Future Scope

**Current limitations**

- Single-user, local-only: no login, and the dev server is not hardened for
  public networks (no TLS).
- SQLite + a request lock: perfect for one user, not for high concurrency.
- No pagination on list endpoints; fine for personal-scale lists.
- No reminders/notifications, recurring tasks, sub-tasks, or attachments.
- Dates are plain dates (no times/timezones); timestamps use local time.

**Natural next steps**

1. User accounts (hashed passwords, per-user data) and serving over HTTPS.
2. Pagination, sorting options, and bulk actions on the API.
3. Recurring tasks, due-date reminders, and file attachments.
4. Export/import (CSV/JSON) and database backups.
5. If the user base grows: swap `http.server` for FastAPI/Flask and SQLite
   for PostgreSQL behind the same repository interfaces — the layered
   design makes that a contained change.

## 18. Troubleshooting / FAQ

| Symptom | Fix |
|---|---|
| `python: command not found` / wrong version | Install Python 3.10+ from python.org; on Windows `py` works too (`py main.py`). Ensure "Add to PATH" was ticked. |
| `OSError: [WinError 10048] address already in use` | Another server is on that port (possibly an earlier `server.py`). Stop it with `Ctrl+C`, or run `python server.py --port 9000`. |
| Website says "Server unreachable" | Start the backend first: `python server.py`, then reload the page. The page alone (opened as a file) cannot load data. |
| Page loads but no tasks | Click **Seed Demo Data**, or add a task/category. An empty database is the intended starting state. |
| Duplicate-category or "still has tasks" errors | Expected behaviour — pick a different name, or supply `--move-to ID` / `--uncategorize` (CLI) or make the choice in the delete dialog (web). |
| Where is my data? | The SQLite file given by `--db` (default `todo.db` in the project folder). Back it up by copying `todo.db` (and its `-wal` file if present) while the app is stopped. |
| Colours look wrong in an old terminal | Run the CLI with `--no-color` (or set `NO_COLOR=1`); the UI falls back to plain ASCII. |
| Port/host for sharing on a LAN | `python server.py --host 0.0.0.0 --port 8000` — note the no-auth limitation in Section 13 before doing this. |

## 19. Conclusion

Todo Manager — Classic Edition delivers the same complete task/category
system through two polished front-ends: a classic terminal CLI and a full
website with a REST backend. Its layered, class-based design (validated
models → repositories → service → thin UI/API layers) keeps business rules
in one place, makes error handling consistent, and makes the codebase easy
to extend — all with zero third-party dependencies and a single SQLite file.
