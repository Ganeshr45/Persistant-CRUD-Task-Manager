from flask import Flask, render_template, request, jsonify, redirect, url_for
import storage

app = Flask(__name__)
app.config["SECRET_KEY"] = "task-crud-file-io-2024"


@app.route("/")
def index():
    stats, err = storage.get_stats()
    return render_template("index.html", stats=stats or {}, file_path=storage.TASKS_FILE, error=err)


@app.route("/tasks", methods=["GET"])
def list_tasks():
    status_filter = request.args.get("status", "all")
    priority_filter = request.args.get("priority", "all")
    search = request.args.get("search", "")
    tasks, err = storage.read_tasks(status_filter, priority_filter, search)
    return jsonify({"tasks": tasks, "error": err})


@app.route("/tasks", methods=["POST"])
def create_task():
    data = request.get_json(force=True)
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Title is required."}), 400
    description = data.get("description", "")
    priority = data.get("priority", "medium")
    due_date = data.get("due_date", "")
    if priority not in ("high", "medium", "low"):
        return jsonify({"error": "Priority must be high, medium, or low."}), 400
    task, err = storage.create_task(title, description, priority, due_date)
    if err:
        return jsonify({"error": err}), 500
    return jsonify({"task": task}), 201


@app.route("/tasks/<task_id>", methods=["GET"])
def get_task(task_id):
    task, err = storage.read_task(task_id)
    if err and err == "Task not found.":
        return jsonify({"error": err}), 404
    if err:
        return jsonify({"error": err}), 500
    return jsonify({"task": task})


@app.route("/tasks/<task_id>", methods=["PUT"])
def update_task(task_id):
    data = request.get_json(force=True)
    fields = {k: v for k, v in data.items() if k in ("title", "description", "priority", "due_date", "status")}
    if "priority" in fields and fields["priority"] not in ("high", "medium", "low"):
        return jsonify({"error": "Invalid priority value."}), 400
    if "status" in fields and fields["status"] not in ("pending", "in_progress", "completed"):
        return jsonify({"error": "Invalid status value."}), 400
    task, err = storage.update_task(task_id, fields)
    if err and err == "Task not found.":
        return jsonify({"error": err}), 404
    if err:
        return jsonify({"error": err}), 500
    return jsonify({"task": task})


@app.route("/tasks/<task_id>", methods=["DELETE"])
def delete_task(task_id):
    ok, err = storage.delete_task(task_id)
    if err and err == "Task not found.":
        return jsonify({"error": err}), 404
    if err:
        return jsonify({"error": err}), 500
    return jsonify({"deleted": True})


@app.route("/stats", methods=["GET"])
def stats():
    data, err = storage.get_stats()
    return jsonify({"stats": data, "error": err})


@app.route("/health")
def health():
    _, err = storage.load_tasks()
    return jsonify({"status": "ok" if not err else "degraded", "file": storage.TASKS_FILE, "error": err})


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000)
