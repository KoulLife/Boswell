"""Boswell recorder, first version. Python standard library only.

    python server.py        then open http://127.0.0.1:8765 in Chrome or Edge

Each recording is saved in the folder layout the analysis spike reads:

    recordings/<id>/
      recording.mp4   (converted from the browser's webm with ffmpeg)
      markers.json
      task.yaml
      input/  output/

Listens on 127.0.0.1 only: recordings never leave this machine unless "분석" is pressed,
which runs experiments/001-analysis-spike and sends key scene images to the model in .env.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
RECORDINGS = HERE / "recordings"
ANALYSIS = HERE.parent / "001-analysis-spike"
PORT = int(os.getenv("BOSWELL_RECORDER_PORT", "8765"))
ID = re.compile(r"^\d{8}-\d{6}$")
TOP_LEVEL = {"recording.webm", "markers.json", "task.yaml"}


def safe_target(rec: Path, path: str) -> Path | None:
    """Only input/<name>, output/<name>, or a known top-level file. No folders, no '..'."""
    parts = [p for p in path.replace("\\", "/").split("/") if p]
    if len(parts) == 1 and parts[0] in TOP_LEVEL:
        return rec / parts[0]
    if len(parts) == 2 and parts[0] in ("input", "output"):
        name = Path(parts[1]).name
        if name and name not in (".", "..") and not name.startswith("."):
            return rec / parts[0] / name
    return None


def to_mp4(rec: Path) -> str:
    """Browser webm has no reliable frame rate or duration; re-encode at a constant 10 fps, max 1920 wide."""
    src, dst = rec / "recording.webm", rec / "recording.mp4"
    if not src.exists():
        return "no recording.webm"
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-r", "10",
                        "-vf", "scale='min(1920,iw)':-2", "-c:v", "libx264", "-preset", "veryfast",
                        "-pix_fmt", "yuv420p", "-an", str(dst)], capture_output=True, text=True)
    if r.returncode != 0:
        return "ffmpeg failed: " + r.stderr[-500:]
    src.unlink()
    return "ok"


def run_analysis(rec: Path) -> dict:
    env = {**os.environ, "FIXTURE": str(rec), "PYTHONIOENCODING": "utf-8"}
    log = []
    for script in ("analyze.py", "vision.py", "questions.py"):
        r = subprocess.run([sys.executable, script], cwd=ANALYSIS, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        log.append(f"$ python {script}\n{r.stdout}{r.stderr}")
        if r.returncode != 0:
            return {"ok": False, "log": "\n".join(log)}
    out = ANALYSIS / "out" / rec.name
    read = lambda p: p.read_text(encoding="utf-8") if p.exists() else ""
    steps = []
    resp = out / "llm" / "response.json"
    if resp.exists():
        steps = json.loads(read(resp)).get("verified", {}).get("kept", {}).get("steps", [])
    return {"ok": True, "log": "\n".join(log), "steps": steps,
            "questions": read(out / "questions.md"), "analysis": read(out / "analysis.md")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.command, self.path.split("?")[0]))

    def send_json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def recording(self, rid: str) -> Path | None:
        rec = RECORDINGS / rid
        return rec if ID.match(rid) and rec.is_dir() else None

    def do_GET(self):
        if urlparse(self.path).path in ("/", "/index.html"):
            body = (HERE / "index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        url = urlparse(self.path)
        parts = [p for p in url.path.split("/") if p]
        # POST /api/recordings -> new folder
        if parts == ["api", "recordings"]:
            rid = datetime.now().strftime("%Y%m%d-%H%M%S")
            rec = RECORDINGS / rid
            (rec / "input").mkdir(parents=True, exist_ok=True)
            (rec / "output").mkdir(exist_ok=True)
            return self.send_json({"id": rid, "folder": str(rec)})
        if len(parts) != 4 or parts[:2] != ["api", "recordings"] or not (rec := self.recording(parts[2])):
            return self.send_error(HTTPStatus.NOT_FOUND)
        action = parts[3]
        # POST /api/recordings/<id>/file?path=input/x.xlsx  body = raw bytes
        if action == "file":
            target = safe_target(rec, unquote(parse_qs(url.query).get("path", [""])[0]))
            if not target:
                return self.send_json({"error": "path not allowed"}, HTTPStatus.BAD_REQUEST)
            left = int(self.headers.get("Content-Length", 0))
            with open(target, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            return self.send_json({"saved": str(target.relative_to(rec))})
        if action == "finish":
            return self.send_json({"video": to_mp4(rec), "folder": str(rec)})
        if action == "analyze":
            return self.send_json(run_analysis(rec))
        if action == "delete":
            shutil.rmtree(rec)
            return self.send_json({"deleted": rec.name})
        self.send_error(HTTPStatus.NOT_FOUND)


def main():
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH: it converts the browser recording to mp4")
    RECORDINGS.mkdir(exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Boswell recorder: http://127.0.0.1:{PORT}  (Chrome or Edge)  recordings -> {RECORDINGS}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
