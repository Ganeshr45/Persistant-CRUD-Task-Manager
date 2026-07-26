import os
import json
import uuid
import shutil
from datetime import datetime

TASKS_FILE = os.path.join(os.path.dirname(__file__), "data", "tasks.txt")
BACKUP_FILE = os.path.join(os.path.dirname(__file__), "data", "tasks.bak.txt")
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _ensure_file():
    os.makedirs(os.path.dirname(TASKS_FILE), exist_ok=True)
    if not os.path.exists(TASKS_FILE):
        with open(TASKS_FILE, "w", encoding="utf-8") as f:
            f.write("")


def _backup():
    if os.path.exists(TASKS_FILE):
        shutil.copy2(TASKS_FILE, BACKUP_FILE)


def _restore_backup():
    if os.path.exists(BACKUP_FILE):
        shutil.copy2(BACKUP_FILE, TASKS_FILE)
        return True
    return False


def _serialize(task: dict) -> str:
    return json.dumps(task, ensure_ascii=False)


def _deserialize(line: str) -> dict | None:
    line = line.strip()
    if not line:
        return None
    try:
        return json.loads(line)
    except (json.JSONDecodeError, ValueError):
        return None


def load_tasks() -> tuple[list[dict], str | None]:
    _ensure_file()
    tasks = []
    error = None
    try:
        with open(TASKS_FILE, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                task = _deserialize(line)
                if task is not None:
                    tasks.append(task)
    except PermissionError:
        error = f"Permission denied reading '{TASKS_FILE}'."
        restored = _restore_backup()
        if restored:
            return load_tasks()[0], error + " Backup restored."
    except OSError as exc:
        error = f"File system error reading tasks: {exc}"
    return tasks, error


def save_tasks(tasks: list[dict]) -> str | None:
    _ensure_file()
    _backup()
    tmp_path = TASKS_FILE + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            for task in tasks:
                f.write(_serialize(task) + "\n")
        os.replace(tmp_path, TASKS_FILE)
        return None
    except PermissionError:
        return f"Permission denied writing to '{TASKS_FILE}'."
    except OSError as exc:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        _restore_backup()
        return f"File system error saving tasks: {exc}"
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def create_task(title: str, description: str, priority: str, due_date: str) -> tuple[dict | None, str | None]:
    tasks, err = load_tasks()
    if err:
        return None, err
    task = {
        "id": str(uuid.uuid4()),
        "title": title.strip(),
        "description": description.strip(),
        "priority": priority,
        "due_date": due_date,
        "status": "pending",
        "created_at": datetime.now().strftime(DATE_FORMAT),
        "updated_at": datetime.now().strftime(DATE_FORMAT),
    }
    tasks.append(task)
    err = save_tasks(tasks)
    if err:
        return None, err
    return task, None


def read_tasks(status_filter: str = "all", priority_filter: str = "all", search: str = "") -> tuple[list[dict], str | None]:
    tasks, err = load_tasks()
    if err:
        return [], err
    if status_filter != "all":
        tasks = [t for t in tasks if t.get("status") == status_filter]
    if priority_filter != "all":
        tasks = [t for t in tasks if t.get("priority") == priority_filter]
    if search:
        q = search.lower()
        tasks = [t for t in tasks if q in t.get("title", "").lower() or q in t.get("description", "").lower()]
    return tasks, None


def read_task(task_id: str) -> tuple[dict | None, str | None]:
    tasks, err = load_tasks()
    if err:
        return None, err
    for task in tasks:
        if task.get("id") == task_id:
            return task, None
    return None, "Task not found."


def update_task(task_id: str, fields: dict) -> tuple[dict | None, str | None]:
    tasks, err = load_tasks()
    if err:
        return None, err
    for i, task in enumerate(tasks):
        if task.get("id") == task_id:
            allowed = {"title", "description", "priority", "due_date", "status"}
            for key, val in fields.items():
                if key in allowed:
                    tasks[i][key] = val
            tasks[i]["updated_at"] = datetime.now().strftime(DATE_FORMAT)
            err = save_tasks(tasks)
            if err:
                return None, err
            return tasks[i], None
    return None, "Task not found."


def delete_task(task_id: str) -> tuple[bool, str | None]:
    tasks, err = load_tasks()
    if err:
        return False, err
    original_len = len(tasks)
    tasks = [t for t in tasks if t.get("id") != task_id]
    if len(tasks) == original_len:
        return False, "Task not found."
    err = save_tasks(tasks)
    if err:
        return False, err
    return True, None


def get_stats() -> tuple[dict, str | None]:
    tasks, err = load_tasks()
    if err:
        return {}, err
    stats = {
        "total": len(tasks),
        "pending": sum(1 for t in tasks if t.get("status") == "pending"),
        "in_progress": sum(1 for t in tasks if t.get("status") == "in_progress"),
        "completed": sum(1 for t in tasks if t.get("status") == "completed"),
        "high": sum(1 for t in tasks if t.get("priority") == "high"),
        "medium": sum(1 for t in tasks if t.get("priority") == "medium"),
        "low": sum(1 for t in tasks if t.get("priority") == "low"),
    }
    return stats, None
