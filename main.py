#!/usr/bin/env python3
"""Entry point.

    python main.py                 -> interactive classic menu UI
    python main.py add-task ...    -> one-shot CLI commands (scriptable)

All commands share the same service layer and error handling: expected
problems (bad id, duplicate category, ...) print ``[ERROR] ...`` and
exit with code 1 instead of a Python traceback.
"""

from __future__ import annotations

import argparse
import sys

from todo_cli.database import Database
from todo_cli.errors import TodoError
from todo_cli.service import TodoService
from todo_cli.style import Style
from todo_cli.ui import ClassicUI


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="todo", description="Todo Manager (Classic Edition) - SQLite CLI")
    p.add_argument("--db", default="todo.db", help="Database file (default: todo.db)")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI colours")
    sub = p.add_subparsers(dest="command")

    sub.add_parser("init", help="Create/open the database (done automatically)")
    sub.add_parser("seed", help="Add demo categories and tasks if empty")

    a = sub.add_parser("add-task", help="Add a task")
    a.add_argument("title")
    a.add_argument("--description", default="")
    a.add_argument("--category", type=int, default=None, help="Category ID")
    a.add_argument("--priority", default="Medium", help="Low | Medium | High")
    a.add_argument("--due", default=None, help="Due date YYYY-MM-DD")

    lst = sub.add_parser("list-tasks", help="List tasks")
    lst.add_argument("--category", type=int, default=None)
    lst.add_argument("--status", choices=["all", "pending", "completed"], default="all")
    lst.add_argument("--search", default=None)

    sh = sub.add_parser("show-task", help="Show one task")
    sh.add_argument("id", type=int)

    e = sub.add_parser("edit-task", help="Edit a task (only given fields change)")
    e.add_argument("id", type=int)
    e.add_argument("--title")
    e.add_argument("--description")
    e.add_argument("--category", type=int, default=None)
    e.add_argument("--no-category", action="store_true", help="Clear the category")
    e.add_argument("--priority")
    e.add_argument("--due", default=None)
    e.add_argument("--clear-due", action="store_true")

    for name, help_text in [("complete", "Mark task completed"),
                            ("reopen", "Reopen a completed task")]:
        c = sub.add_parser(name, help=help_text)
        c.add_argument("id", type=int)

    d = sub.add_parser("delete-task", help="Delete a task")
    d.add_argument("id", type=int)
    d.add_argument("--yes", action="store_true", help="Skip confirmation")

    sub.add_parser("clear-completed", help="Delete all completed tasks")

    sub.add_parser("add-category", help="Add a category").add_argument("name")
    sub.add_parser("list-categories", help="List categories")

    r = sub.add_parser("rename-category", help="Rename a category")
    r.add_argument("id", type=int)
    r.add_argument("name")

    dc = sub.add_parser("delete-category", help="Delete a category")
    dc.add_argument("id", type=int)
    dc.add_argument("--move-to", type=int, default=None, metavar="ID",
                    help="Move its tasks to this category")
    dc.add_argument("--uncategorize", action="store_true",
                    help="Leave its tasks without a category")
    dc.add_argument("--yes", action="store_true", help="Skip confirmation")

    sub.add_parser("stats", help="Show statistics")
    return p


def run_command(args, service: TodoService, ui: ClassicUI) -> int:
    cmd = args.command
    if cmd == "init":
        ui.show_success(f"Database ready at '{args.db}'.")
    elif cmd == "seed":
        ui.show_success("Demo data added.") if service.seed_demo_data() \
            else ui.show_info("Database is not empty - demo data skipped.")
    elif cmd == "add-task":
        task = service.create_task(args.title, args.description, args.category,
                                   args.priority, args.due)
        ui.show_success(f"Task #{task.id} '{task.title}' added.")
    elif cmd == "list-tasks":
        ui.print_tasks(service.list_tasks(category_id=args.category,
                                          status=args.status, search=args.search))
    elif cmd == "show-task":
        ui.print_task(service.get_task(args.id))
    elif cmd == "edit-task":
        changes = {}
        if args.title is not None:
            changes["title"] = args.title
        if args.description is not None:
            changes["description"] = args.description
        if args.no_category:
            changes["category_id"] = None
        elif args.category is not None:
            changes["category_id"] = args.category
        if args.priority is not None:
            changes["priority"] = args.priority
        if args.clear_due:
            changes["due_date"] = None
        elif args.due is not None:
            changes["due_date"] = args.due
        if not changes:
            raise TodoError("Nothing to edit - pass at least one --option.")
        ui.show_success(f"Task #{service.update_task(args.id, **changes).id} updated.")
    elif cmd == "complete":
        t = service.complete_task(args.id)
        ui.show_success(f"Task #{t.id} '{t.title}' completed.")
    elif cmd == "reopen":
        t = service.reopen_task(args.id)
        ui.show_success(f"Task #{t.id} '{t.title}' reopened.")
    elif cmd == "delete-task":
        task = service.get_task(args.id)
        if not args.yes and not ui.ask_confirm(f"Delete task #{task.id} '{task.title}'?"):
            ui.show_info("Cancelled - task kept.")
        else:
            service.delete_task(args.id)
            ui.show_success(f"Task #{task.id} deleted.")
    elif cmd == "clear-completed":
        ui.show_success(f"Deleted {service.clear_completed()} completed task(s).")
    elif cmd == "add-category":
        c = service.create_category(args.name)
        ui.show_success(f"Category #{c.id} '{c.name}' created.")
    elif cmd == "list-categories":
        ui.print_categories()
    elif cmd == "rename-category":
        c = service.rename_category(args.id, args.name)
        ui.show_success(f"Category #{c.id} renamed to '{c.name}'.")
    elif cmd == "delete-category":
        category = service.get_category(args.id)
        count = service.categories.count_tasks(args.id)
        if count and args.move_to is None and not args.uncategorize:
            raise TodoError(
                f"Category '{category.name}' still has {count} task(s). "
                "Pass --move-to ID or --uncategorize.")
        if not args.yes and not ui.ask_confirm(f"Delete category '{category.name}'?"):
            ui.show_info("Cancelled - category kept.")
        else:
            replacement = args.move_to if args.move_to is not None else None
            service.delete_category(args.id, replacement_id=replacement)
            ui.show_success(f"Category '{category.name}' deleted.")
    elif cmd == "stats":
        ui.print_stats()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    style = Style(enabled=False) if args.no_color else Style()
    try:
        with Database(args.db) as db:
            service = TodoService(db)
            ui = ClassicUI(service, style, db_path=args.db)
            if args.command is None:
                ui.run()  # classic interactive menu
                return 0
            return run_command(args, service, ui)
    except TodoError as exc:
        print(Style(enabled=style.enabled).error(f"[ERROR] {exc}"), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye! Stay organized.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
