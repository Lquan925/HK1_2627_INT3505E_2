"""A small JSON API for the Docker and GitHub Actions exercise."""

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.get("/")
def index():
    return jsonify(service="flask-api", endpoints=["/health", "/api/hello"])


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/api/hello")
def hello():
    name = request.args.get("name", "World").strip() or "World"
    return jsonify(message=f"Hello, {name}!")
