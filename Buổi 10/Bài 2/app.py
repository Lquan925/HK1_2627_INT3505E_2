"""Books CRUD adapted from session 8, with four protection layers."""
import argparse
import os
import secrets
from pathlib import Path

from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
from marshmallow import Schema, ValidationError, fields, validate
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from models import Book, db
from auth import init_auth, require_auth


class BookInput(Schema):
    title = fields.String(required=True, validate=[validate.Length(min=1, max=200), validate.Regexp(r"(?s).*\S")])
    author = fields.String(required=True, validate=[validate.Length(min=1, max=200), validate.Regexp(r"(?s).*\S")])
    year = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1450, max=2100))
    isbn = fields.String(allow_none=True, validate=validate.Regexp(r"^\d{13}$"))


book_schema = BookInput()


def create_app(config=None, cfg=None):
    """Application factory. ``cfg`` is accepted for lecture-code compatibility."""
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///" + str(Path(__file__).resolve().parent / "instance" / "books.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JSON_SORT_KEYS=False,
        TESTING=False,
        MAX_CONTENT_LENGTH=16 * 1024,
        JWT_SECRET_KEY=os.environ.get("JWT_SECRET_KEY") or secrets.token_hex(32),
        FORCE_HTTPS=True,
        DEMO_MODE=False,
        RATELIMIT_STORAGE_URI=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
        RATELIMIT_HEADERS_ENABLED=True,
        RATELIMIT_DEFAULT="60 per minute",
    )
    app.config.update(config or cfg or {})
    (Path(__file__).resolve().parent / "instance").mkdir(exist_ok=True)
    Talisman(
        app,
        force_https=app.config["FORCE_HTTPS"],
        frame_options="DENY",
        content_security_policy={"default-src": "'none'", "frame-ancestors": "'none'"},
        referrer_policy="no-referrer",
    )
    limiter = Limiter(get_remote_address, app=app)
    init_auth(app, limiter)
    db.init_app(app)

    with app.app_context():
        db.create_all()

    def error(status, code, message, errors=None):
        payload = {"code": code, "message": message}
        if errors is not None:
            payload["errors"] = errors
        return jsonify(payload), status

    def parse_book():
        data = request.get_json()
        if not isinstance(data, dict):
            raise ValidationError({"body": ["Expected a JSON object."]})
        if isinstance(data.get("year"), bool):
            raise ValidationError({"year": ["Expected an integer, not a boolean."]})
        return book_schema.load(data)

    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        response = exc.get_response()
        response.data = app.json.dumps({"code": exc.name.upper().replace(" ", "_"), "message": exc.description})
        response.content_type = "application/json"
        return response

    @app.errorhandler(ValidationError)
    def handle_validation(exc):
        details = [
            {"field": field, "message": "; ".join(map(str, messages))}
            for field, messages in exc.messages.items()
        ]
        return error(400, "VALIDATION_ERROR", "Invalid book data", details)

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/books")
    @require_auth
    def list_books():
        query = Book.query.filter_by(owner_id=g.user_id).order_by(Book.id)
        if author := request.args.get("author"):
            query = query.filter_by(author=author)
        if request.args.get("year") is not None:
            try:
                year = int(request.args["year"])
            except ValueError:
                return error(400, "VALIDATION_ERROR", "year must be an integer", [
                    {"field": "year", "message": "Expected an integer."}
                ])
            query = query.filter_by(year=year)
        try:
            page = int(request.args.get("page", "1"))
        except ValueError:
            return error(400, "VALIDATION_ERROR", "page must be an integer", [
                {"field": "page", "message": "Expected an integer."}
            ])
        if page < 1:
            return error(400, "VALIDATION_ERROR", "page must be >= 1", [
                {"field": "page", "message": "Must be >= 1."}
            ])
        size = 20
        books = query.offset((page - 1) * size).limit(size).all()
        return jsonify([book.to_dict() for book in books])

    @app.get("/books/<book_id>")
    @require_auth
    def get_book(book_id):
        if not book_id.isdecimal() or int(book_id) < 1:
            return error(400, "INVALID_ID", "Book id must be a positive integer")
        book = db.session.get(Book, int(book_id))
        if book is None:
            return error(404, "NOT_FOUND", "Book not found")
        if book.owner_id != g.user_id:
            return error(403, "FORBIDDEN", "You do not own this book")
        return jsonify(book.to_dict())

    @app.post("/books")
    @require_auth
    def create_book():
        data = parse_book()
        book = Book(owner_id=g.user_id, **data)
        db.session.add(book)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return error(409, "CONFLICT", "ISBN already exists")
        return jsonify(book.to_dict()), 201, {"Location": f"/books/{book.id}"}

    @app.put("/books/<book_id>")
    @require_auth
    def update_book(book_id):
        if not book_id.isdecimal() or int(book_id) < 1:
            return error(400, "INVALID_ID", "Book id must be a positive integer")
        book = db.session.get(Book, int(book_id))
        if book is None:
            return error(404, "NOT_FOUND", "Book not found")
        if book.owner_id != g.user_id:
            return error(403, "FORBIDDEN", "You do not own this book")
        data = parse_book()
        # PUT replaces optional values when omitted.
        for field in ("title", "author", "year", "isbn"):
            setattr(book, field, data.get(field))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return error(409, "CONFLICT", "ISBN already exists")
        return jsonify(book.to_dict())

    @app.delete("/books/<book_id>")
    @require_auth
    def delete_book(book_id):
        if not book_id.isdecimal() or int(book_id) < 1:
            return error(400, "INVALID_ID", "Book id must be a positive integer")
        book = db.session.get(Book, int(book_id))
        if book is None:
            return error(404, "NOT_FOUND", "Book not found")
        if book.owner_id != g.user_id:
            return error(403, "FORBIDDEN", "You do not own this book")
        db.session.delete(book)
        db.session.commit()
        return "", 204

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--demo", action="store_true", help="Enable the documented local demo accounts")
    parser.add_argument("--http", action="store_true", help="Allow local HTTP instead of redirecting to HTTPS")
    args = parser.parse_args()
    application = create_app({"DEMO_MODE": args.demo, "FORCE_HTTPS": not args.http})
    application.run(host="127.0.0.1", port=args.port, debug=False)
