"""JWT bearer authentication; demonstration accounts are explicitly opt-in."""
import os
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import abort, current_app, g, jsonify, request
from marshmallow import Schema, fields, validate
from werkzeug.security import check_password_hash, generate_password_hash


class LoginInput(Schema):
    user = fields.String(required=True, validate=validate.Length(min=1, max=100))
    pwd = fields.String(required=True, validate=validate.Length(min=1, max=128))


def make_token(user, kind):
    now = datetime.now(timezone.utc)
    lifetime = 900 if kind == "access" else 86400
    return jwt.encode(
        {"sub": user, "type": kind, "iat": now, "exp": now + timedelta(seconds=lifetime)},
        current_app.config["JWT_SECRET_KEY"], algorithm="HS256",
    )


def read_token(kind):
    parts = request.headers.get("Authorization", "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        abort(401, description="A valid Bearer token is required")
    try:
        claims = jwt.decode(
            parts[1], current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"],
            options={"require": ["sub", "type", "exp", "iat"]},
        )
    except jwt.InvalidTokenError:
        abort(401, description="Invalid or expired token")
    if claims["type"] != kind:
        abort(403, description="Wrong token type")
    if claims["sub"] not in current_app.config["USER_HASHES"]:
        abort(401, description="Invalid or expired token")
    return claims["sub"]


def require_auth(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        g.user_id = read_token("access")
        return view(*args, **kwargs)
    return wrapped


def init_auth(app, limiter):
    users = {}
    if app.config["DEMO_MODE"]:
        users.update(lab="StrongLab123!", bob="StrongBob123!")
    if os.environ.get("LAB_USER") and os.environ.get("LAB_PASSWORD"):
        users[os.environ["LAB_USER"]] = os.environ["LAB_PASSWORD"]
    app.config["USER_HASHES"] = {user: generate_password_hash(pwd) for user, pwd in users.items()}
    dummy_hash = generate_password_hash("dummy-password-not-an-account")

    @app.post("/auth/login")
    @limiter.limit("5 per minute")
    def login():
        data = LoginInput().load(request.get_json())
        stored_hash = app.config["USER_HASHES"].get(data["user"], dummy_hash)
        valid = check_password_hash(stored_hash, data["pwd"])
        if not valid or data["user"] not in app.config["USER_HASHES"]:
            abort(401, description="Invalid credentials")
        response = jsonify(
            access_token=make_token(data["user"], "access"),
            refresh_token=make_token(data["user"], "refresh"),
            token_type="Bearer", expires_in=900,
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/auth/refresh")
    def refresh():
        user = read_token("refresh")
        response = jsonify(access_token=make_token(user, "access"), expires_in=900)
        response.headers["Cache-Control"] = "no-store"
        return response
