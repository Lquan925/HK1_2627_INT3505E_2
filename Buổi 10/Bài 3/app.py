"""Flask API with real Prometheus instrumentation; local teaching workload."""
import random
import time
import json
from pathlib import Path

from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint", excluded_paths=["/health"])
metrics.info("flask_api_info", "Monitored Flask API", version="1.0.0")


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/api/hello")
def hello():
    return jsonify(message="Hello, " + request.args.get("name", "World") + "!")


@app.get("/api/work")
def work():
    # Controlled local demo endpoint to exercise RED graphs and the alert.
    time.sleep(random.uniform(0.02, 0.16))
    if request.args.get("fail") == "1":
        return jsonify(error="intentional_demo_failure"), 500
    return jsonify(result="ok")


@app.post("/demo/alerts")
@metrics.do_not_track()
def alert_webhook():
    # Local-only demo receiver: no mail or external messages are sent.
    target = Path(__file__).parent / ".runtime" / "alert-events.jsonl"
    target.parent.mkdir(exist_ok=True)
    with target.open("a", encoding="utf-8") as log:
        log.write(json.dumps(request.get_json()) + "\n")
    return jsonify(received=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5010, debug=False, threaded=True)
