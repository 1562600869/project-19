"""Lightweight local HTTP server with in-memory task CRUD and CORS support."""

import json
import uuid
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler

HOST = "127.0.0.1"
PORT = 8080

# In-memory task store: {id: task_dict}
tasks: dict[str, dict] = {}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TaskHandler(BaseHTTPRequestHandler):
    """Handles /api/tasks endpoints with full CRUD."""

    # ── CORS helpers ──────────────────────────────────────────────

    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status: int, body):
        self.send_response(status)
        self._set_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(body, ensure_ascii=False).encode())

    def _read_body(self) -> dict | None:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return None
        raw = self.rfile.read(length)
        return json.loads(raw)

    # ── Routing ───────────────────────────────────────────────────

    def _parse_path(self) -> tuple[bool, str | None]:
        """Return (matched, task_id | None).

        /api/tasks      -> (True, None)
        /api/tasks/<id> -> (True, id)
        anything else   -> (False, None)
        """
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        if len(parts) == 2 and parts == ["api", "tasks"]:
            return True, None
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "tasks":
            return True, parts[2]
        return False, None

    # ── HTTP verbs ────────────────────────────────────────────────

    def do_OPTIONS(self):
        self.send_response(204)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        matched, task_id = self._parse_path()
        if not matched:
            self._send_json(404, {"error": "Not found"})
            return

        if task_id is None:
            self._send_json(200, list(tasks.values()))
        else:
            task = tasks.get(task_id)
            if task is None:
                self._send_json(404, {"error": f"Task {task_id} not found"})
            else:
                self._send_json(200, task)

    def do_POST(self):
        matched, task_id = self._parse_path()
        if not matched or task_id is not None:
            self._send_json(404, {"error": "Not found"})
            return

        body = self._read_body()
        if not body or "title" not in body:
            self._send_json(400, {"error": "Field 'title' is required"})
            return

        new_id = uuid.uuid4().hex[:8]
        ts = now_iso()
        task = {
            "id": new_id,
            "title": body["title"],
            "description": body.get("description", ""),
            "completed": body.get("completed", False),
            "created_at": ts,
            "updated_at": ts,
        }
        tasks[new_id] = task
        self._send_json(201, task)

    def do_PUT(self):
        matched, task_id = self._parse_path()
        if not matched:
            self._send_json(404, {"error": "Not found"})
            return
        if task_id is None:
            self._send_json(405, {"error": "PUT requires a task id"})
            return

        task = tasks.get(task_id)
        if task is None:
            self._send_json(404, {"error": f"Task {task_id} not found"})
            return

        body = self._read_body()
        if not body:
            self._send_json(400, {"error": "Request body is required"})
            return

        for field in ("title", "description", "completed"):
            if field in body:
                task[field] = body[field]
        task["updated_at"] = now_iso()
        self._send_json(200, task)

    def do_DELETE(self):
        matched, task_id = self._parse_path()
        if not matched:
            self._send_json(404, {"error": "Not found"})
            return
        if task_id is None:
            self._send_json(405, {"error": "DELETE requires a task id"})
            return

        if task_id not in tasks:
            self._send_json(404, {"error": f"Task {task_id} not found"})
            return

        del tasks[task_id]
        self.send_response(204)
        self._set_cors_headers()
        self.end_headers()

    # suppress default logging noise
    def log_message(self, fmt, *args):
        print(f"[{self.command}] {self.path} -> {args[1] if len(args) > 1 else ''}")


def main():
    server = HTTPServer((HOST, PORT), TaskHandler)
    print(f"Task API server running on http://{HOST}:{PORT}/api/tasks")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
