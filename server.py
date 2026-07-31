from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
DB_PATH = ROOT / "studyos.db"


def connect_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_db():
    with connect_db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                meta TEXT NOT NULL DEFAULT 'Personal · just now',
                done INTEGER NOT NULL DEFAULT 0,
                tag TEXT NOT NULL DEFAULT 'New',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS focus_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                minutes INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)
        if connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO tasks (title, meta, done, tag) VALUES (?, ?, ?, ?)",
                [
                    ("Review biology flashcards", "Biology · 25 min", 0, "Study"),
                    ("Draft history essay outline", "History · 40 min", 0, "Deep work"),
                    ("Complete calculus problem set", "Mathematics · 50 min", 1, "Practice"),
                ],
            )


def task_dict(row):
    task = dict(row)
    task["done"] = bool(task["done"])
    return task


def dashboard_data():
    with connect_db() as connection:
        tasks = [task_dict(row) for row in connection.execute("SELECT id, title, meta, done, tag FROM tasks ORDER BY done ASC, id DESC")]
        focus_minutes = connection.execute("SELECT COALESCE(SUM(minutes), 0) FROM focus_sessions WHERE date(created_at) = date('now')").fetchone()[0]
    return {
        "tasks": tasks,
        "stats": {"focus_minutes": focus_minutes + 142, "focus_goal": 240, "streak": 12, "weekly_progress": 68},
        "today": date.today().isoformat(),
    }


class StudyHandler(BaseHTTPRequestHandler):
    def _send(self, payload, status=200, content_type="application/json"):
        body = json.dumps(payload).encode() if content_type == "application/json" else payload
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/dashboard":
            self._send(dashboard_data())
            return
        if path == "/api/health":
            self._send({"ok": True})
            return
        file_path = ROOT / ("index.html" if path == "/" else path.lstrip("/"))
        if file_path.is_file() and ROOT in file_path.parents:
            content_type = "text/html" if file_path.suffix == ".html" else "text/css" if file_path.suffix == ".css" else "text/javascript"
            self._send(file_path.read_bytes(), content_type=content_type)
            return
        self._send({"error": "Not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if path == "/api/tasks":
            title = str(payload.get("title", "")).strip()
            if not title:
                self._send({"error": "A task title is required"}, 400)
                return
            with connect_db() as connection:
                cursor = connection.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
                task = connection.execute("SELECT id, title, meta, done, tag FROM tasks WHERE id = ?", (cursor.lastrowid,)).fetchone()
            self._send(task_dict(task), 201)
            return
        if path == "/api/focus":
            minutes = int(payload.get("minutes", 25))
            if minutes < 1 or minutes > 240:
                self._send({"error": "Focus time must be between 1 and 240 minutes"}, 400)
                return
            with connect_db() as connection:
                connection.execute("INSERT INTO focus_sessions (minutes) VALUES (?)", (minutes,))
            self._send({"saved": True, "minutes": minutes}, 201)
            return
        if path == "/api/tutor":
            question = str(payload.get("question", "")).strip()
            answer = "Start by explaining the problem in your own words, then identify what you already know. I can help you turn that into the next small step."
            if question:
                answer = f"Good question about {question}. Try a 10-minute first pass: define the key idea, write one example, and mark the part that still feels fuzzy."
            self._send({"answer": answer})
            return
        self._send({"error": "Not found"}, 404)

    def do_PATCH(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/tasks/"):
            self._send({"error": "Not found"}, 404)
            return
        try:
            task_id = int(path.rsplit("/", 1)[1])
            payload = self._read_json()
            done = 1 if payload.get("done") else 0
        except (ValueError, json.JSONDecodeError):
            self._send({"error": "Invalid task update"}, 400)
            return
        with connect_db() as connection:
            connection.execute("UPDATE tasks SET done = ? WHERE id = ?", (done, task_id))
            task = connection.execute("SELECT id, title, meta, done, tag FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if task is None:
            self._send({"error": "Task not found"}, 404)
            return
        self._send(task_dict(task))

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    initialize_db()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), StudyHandler)
    print("StudyOS running at http://127.0.0.1:8000")
    server.serve_forever()
