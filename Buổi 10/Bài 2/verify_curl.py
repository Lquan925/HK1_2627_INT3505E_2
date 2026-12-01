"""Run actual curl against an isolated local API and save reproducible evidence."""
import json
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from werkzeug.serving import make_server

from app import create_app
from models import db


def main():
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise SystemExit("curl is required")
    logs = ["Actual curl evidence: " + datetime.now(timezone.utc).isoformat(),
            "Local demo, isolated temporary SQLite DB; tokens redacted."]
    with tempfile.TemporaryDirectory(prefix="bai2-curl-") as temp:
        app = create_app({
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (Path(temp) / "books.db").as_posix(),
            "DEMO_MODE": True, "FORCE_HTTPS": False,
        })
        server = make_server("127.0.0.1", 0, app)
        base = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def call(label, method, path, expected, body=None, token=None, raw=None, content_type="application/json"):
            args = [curl, "--silent", "--show-error", "--noproxy", "*", "--max-time", "5", "--include", "-X", method, base + path]
            shown = ["curl", "-i", "-X", method, base + path]
            if token:
                args += ["-H", "Authorization: Bearer " + token]
                shown += ["-H", "'Authorization: Bearer <TOKEN>'"]
            payload = raw if raw is not None else (json.dumps(body) if body is not None else None)
            if payload is not None:
                # stdin avoids the different JSON quoting rules of Windows shells.
                args += ["-H", "Content-Type: " + content_type, "--data-binary", "@-"]
                shown += ["-H", repr("Content-Type: " + content_type), "--data-binary", repr(payload)]
            result = subprocess.run(args, input=payload, capture_output=True, text=True, encoding="utf-8", check=True)
            headers, _, text = result.stdout.partition("\n\n")
            status = int(headers.splitlines()[0].split()[1])
            data = json.loads(text) if text.strip() else None
            safe_body = dict(data) if isinstance(data, dict) else data
            if isinstance(safe_body, dict):
                for key in ("access_token", "refresh_token"):
                    if key in safe_body:
                        safe_body[key] = "<REDACTED>"
            logs.extend(["", label, "$ " + " ".join(shown), headers,
                         json.dumps(safe_body, ensure_ascii=False) if safe_body is not None else "", f"Expected {expected}; actual {status}"])
            assert status == expected, f"{label}: {status} != {expected}: {text}"
            print(f"PASS {label}: HTTP {status}")
            return data, headers.lower()

        try:
            _, headers = call("1. TALISMAN headers", "GET", "/health", 200)
            assert "x-content-type-options: nosniff" in headers
            assert "x-frame-options: deny" in headers
            assert "content-security-policy: default-src 'none'; frame-ancestors 'none'" in headers
            assert "referrer-policy: no-referrer" in headers
            call("2a. AUTH missing token", "GET", "/books", 401)
            call("2b. AUTH invalid token", "GET", "/books", 401, token="invalid-token")
            login, _ = call("AUTH login lab", "POST", "/auth/login", 200, {"user": "lab", "pwd": "StrongLab123!"})
            token = login["access_token"]
            bob, _ = call("AUTH login bob", "POST", "/auth/login", 200, {"user": "bob", "pwd": "StrongBob123!"})
            call("AUTH refresh valid", "POST", "/auth/refresh", 200, token=login["refresh_token"])
            call("AUTH access cannot refresh", "POST", "/auth/refresh", 403, token=token)
            call("AUTH refresh cannot access CRUD", "GET", "/books", 403, token=login["refresh_token"])
            now = datetime.now(timezone.utc)
            expired = jwt.encode({"sub": "lab", "type": "access", "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1)}, app.config["JWT_SECRET_KEY"], algorithm="HS256")
            call("AUTH expired token", "GET", "/books", 401, token=expired)
            book = {"title": "API Security", "author": "Quan", "year": 2026, "isbn": "1234567890123"}
            created, _ = call("CRUD create", "POST", "/books", 201, book, token)
            path = f"/books/{created['id']}"
            call("CRUD read", "GET", path, 200, token=token)
            for method in ("GET", "PUT", "DELETE"):
                call("AUTH ownership " + method, method, path, 403, book if method == "PUT" else None, bob["access_token"])
            rows, _ = call("AUTH list only own books", "GET", "/books", 200, token=bob["access_token"])
            assert rows == []
            for label, body in [
                ("missing title", {"author": "Quan"}),
                ("blank title", {"title": "   ", "author": "Quan"}),
                ("wrong year type", {**book, "year": "2026"}),
                ("boolean year", {**book, "year": True}),
                ("year out of range", {**book, "year": 9999}),
                ("invalid ISBN", {**book, "isbn": "abc"}),
                ("unknown owner field", {**book, "owner_id": "bob"}),
                ("JSON array", []),
            ]:
                call("3. VALIDATION " + label, "POST", "/books", 400, body, token)
            call("VALIDATION malformed JSON", "POST", "/books", 400, token=token, raw="{")
            call("VALIDATION wrong content type", "POST", "/books", 415, token=token, raw="{}", content_type="text/plain")
            call("VALIDATION body too large", "POST", "/books", 413, {"title": "x" * 17000}, token)
            rows, _ = call("VALIDATION rejected inputs did not insert", "GET", "/books", 200, token=token)
            assert len(rows) == 1 and rows[0]["id"] == created["id"]
            call("CRUD duplicate ISBN", "POST", "/books", 409, book, token)
            changed, _ = call("CRUD update", "PUT", path, 200, {"title": "Updated", "author": "Quan"}, token)
            assert changed["title"] == "Updated" and changed["isbn"] is None
            call("CRUD delete", "DELETE", path, 204, token=token)
            call("CRUD read deleted", "GET", path, 404, token=token)
            # Two successful logins above consumed two of the five login requests.
            for attempt in range(1, 4):
                call(f"4. RATE LIMIT wrong login {attempt}", "POST", "/auth/login", 401, {"user": "lab", "pwd": "wrong"})
            _, headers = call("4. RATE LIMIT sixth login blocked", "POST", "/auth/login", 429, {"user": "lab", "pwd": "wrong"})
            assert "retry-after:" in headers and "x-ratelimit-limit: 5" in headers
            assert "x-ratelimit-remaining: 0" in headers
            assert "x-content-type-options: nosniff" in headers
            # HTTPS behavior also checked with Flask's HTTPS-aware test client.
            secure_app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "FORCE_HTTPS": True})
            with secure_app.test_client() as client:
                assert client.get("/health", base_url="http://localhost").status_code == 302
                secure = client.get("/health", base_url="https://localhost")
                assert "max-age=" in secure.headers["Strict-Transport-Security"]
            with secure_app.app_context():
                db.engine.dispose()
            logs += ["", "Additional Flask test-client checks: HTTPS redirect 302; HSTS on HTTPS: PASS.",
                     "PASS: all four protection layers and CRUD verified."]
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
            target = Path(__file__).resolve().parent / "reports" / "curl-results.txt"
            target.parent.mkdir(exist_ok=True)
            target.write_text("\n".join(logs) + "\n", encoding="utf-8")
            print("Evidence:", target)


if __name__ == "__main__":
    main()
