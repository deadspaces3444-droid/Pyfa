"""Local Python API for the Pyfa Web hybrid client.

Keeps user fits in SQLite and reuses the same public EVE killmail loader contract.
Run from this directory with: python server.py --host 127.0.0.1 --port 8080
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
STATIC_FILES = {
    "/": "index.html", "/index.html": "index.html", "/app.js": "app.js",
    "/styles.css": "styles.css", "/manifest.webmanifest": "manifest.webmanifest",
    "/service-worker.js": "service-worker.js", "/data/fitting-types.js": "data/fitting-types.js",
}
MAX_BODY = 1_000_000
MAX_FITS = 500
FIT_HEADER = re.compile(r"(?m)^\s*\[[^\]\r\n]+,\s*[^\]\r\n]+\]\s*$")

# Share the Pyfa report normalizer during in-tree development; the standalone web
# repository ships the identical MIT module beside this server.
try:
    if __package__:
        from .battle_reports import load_report
    else:
        from battle_reports import load_report
except ImportError:
    sys.path.insert(0, str(ROOT.parent))
    from fleet_advisor_3d.zkillboard import load_report


def database_path():
    configured = os.environ.get("PYFA_WEB_DB")
    if configured:
        path = Path(configured).expanduser()
    else:
        path = Path.home() / ".local" / "share" / "pyfa-web" / "fits.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def connect():
    db = sqlite3.connect(database_path(), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS fits (id TEXT PRIMARY KEY, ship TEXT NOT NULL, name TEXT NOT NULL, raw TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL)")
    return db


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def valid_fit(fit):
    if not isinstance(fit, dict) or not isinstance(fit.get("raw"), str):
        return None
    raw = fit["raw"].strip()
    headers = FIT_HEADER.findall(raw)
    if len(headers) != 1 or len(raw) > 50_000:
        return None
    match = re.match(r"^\s*\[([^,\]]+),\s*([^\]]+)\]", raw)
    if not match:
        return None
    fit_id = str(fit.get("id") or uuid.uuid4())[:100]
    created = str(fit.get("created") or now_iso())[:64]
    return {"id": fit_id, "ship": match.group(1).strip(), "name": match.group(2).strip(), "raw": raw, "created": created, "updated": now_iso()}


class Handler(SimpleHTTPRequestHandler):
    server_version = "PyfaWeb/0.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Некорректный Content-Length")
        if length <= 0 or length > MAX_BODY:
            raise ValueError("Тело запроса пустое или превышает 1 MB")
        if "application/json" not in self.headers.get("Content-Type", ""):
            raise ValueError("Ожидается Content-Type: application/json")
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Некорректный JSON: %s" % exc)

    def do_GET(self):
        if self.path == "/api/fits":
            with connect() as db:
                rows = db.execute("SELECT id,ship,name,raw,created,updated FROM fits ORDER BY updated DESC").fetchall()
            self._json(200, {"fits": [dict(row) for row in rows]})
            return
        if self.path.startswith("/api/"):
            self._json(404, {"error": "API route not found"})
            return
        relative = STATIC_FILES.get(urlparse(self.path).path)
        if not relative:
            self._json(404, {"error": "Not found"})
            return
        target = ROOT / relative
        try:
            body = target.read_bytes()
        except OSError:
            self._json(404, {"error": "Static asset not found"})
            return
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            data = self._body()
            if self.path == "/api/reports/load":
                url = data.get("url") if isinstance(data, dict) else None
                if not isinstance(url, str) or len(url) > 2048:
                    raise ValueError("Укажите HTTPS-ссылку EVE Tools или zKillboard")
                try:
                    report = load_report(url)
                except Exception as exc:
                    # Use an application-level 422, not 502: reverse proxies often replace
                    # upstream 502 bodies with HTML, breaking the JSON client contract.
                    self._json(422, {"error": str(exc), "kind": "report_load_failed"})
                    return
                self._json(200, report)
                return
            if self.path == "/api/fits":
                if not isinstance(data, dict):
                    raise ValueError("Ожидается объект fit")
                fit = valid_fit(data)
                if fit is None:
                    raise ValueError("Fit должен содержать один корректный EFT-блок размером до 50 KB")
                with connect() as db:
                    db.execute("INSERT INTO fits (id,ship,name,raw,created,updated) VALUES (:id,:ship,:name,:raw,:created,:updated) ON CONFLICT(id) DO UPDATE SET ship=excluded.ship,name=excluded.name,raw=excluded.raw,updated=excluded.updated", fit)
                self._json(201, {"fit": fit})
                return
            self._json(404, {"error": "API route not found"})
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
        except sqlite3.Error as exc:
            self._json(500, {"error": "Storage error: %s" % exc})

    def do_PUT(self):
        if self.path != "/api/fits":
            self._json(404, {"error": "API route not found"})
            return
        try:
            data = self._body()
            items = data.get("fits") if isinstance(data, dict) else None
            if not isinstance(items, list) or len(items) > MAX_FITS:
                raise ValueError("Ожидается список из не более 500 фитов")
            fits = [valid_fit(item) for item in items]
            if any(item is None for item in fits):
                raise ValueError("Список содержит некорректный EFT-фит")
            with connect() as db:
                for fit in fits:
                    db.execute("INSERT INTO fits (id,ship,name,raw,created,updated) VALUES (:id,:ship,:name,:raw,:created,:updated) ON CONFLICT(id) DO UPDATE SET ship=excluded.ship,name=excluded.name,raw=excluded.raw,updated=excluded.updated", fit)
            self._json(200, {"saved": len(fits)})
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
        except sqlite3.Error as exc:
            self._json(500, {"error": "Storage error: %s" % exc})

    def do_DELETE(self):
        prefix = "/api/fits/"
        if not self.path.startswith(prefix):
            self._json(404, {"error": "API route not found"})
            return
        fit_id = unquote(self.path[len(prefix):]).split("?", 1)[0]
        with connect() as db:
            cursor = db.execute("DELETE FROM fits WHERE id=?", (fit_id,))
        self._json(200, {"deleted": cursor.rowcount > 0})

    def log_message(self, fmt, *args):
        # Keep the simple local server quiet; API errors are returned to the caller.
        if not self.path.startswith("/api/"):
            super().log_message(fmt, *args)


def main():
    parser = argparse.ArgumentParser(description="Pyfa Web: battle reports and persistent EFT fit library")
    parser.add_argument("--host", default=os.environ.get("PYFA_WEB_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PYFA_WEB_PORT", "8080")))
    args = parser.parse_args()
    connect().close()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print("Pyfa Web running at http://%s:%s (SQLite: %s)" % (args.host, args.port, database_path()))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
