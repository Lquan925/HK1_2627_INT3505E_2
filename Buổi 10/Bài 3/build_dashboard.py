"""Create the version-controlled Grafana dashboard JSON (four RED panels)."""
import json
from pathlib import Path

RATE = 'sum(rate(flask_http_request_total{job="flask-api"}[1m]))'
ERROR = '100 * ((sum(rate(flask_http_request_total{job="flask-api",status=~"5.."}[1m])) or vector(0)) / clamp_min(' + RATE + ', 0.001))'


def latency(q):
    return f'histogram_quantile({q}, sum by (le) (rate(flask_http_request_duration_seconds_bucket{{job="flask-api"}}[1m])))'


def build():
    specs = [
        ("R / Request rate", RATE, "reqps", "#73BF69", "Requests / second", "Number of HTTP requests per second; excludes health and metrics scrapes."),
        ("E / Server error ratio", ERROR, "percent", "#F2495C", "HTTP 5xx / all requests", "HTTP 5xx as a percentage of all requests. Alert: above 5% for 1 minute."),
        ("D / Latency p95", latency(0.95), "s", "#5794F2", "95th percentile", "95% of requests complete below this duration, estimated from histogram buckets."),
        ("D / Latency p99", latency(0.99), "s", "#FF9830", "99th percentile", "Tail latency, estimated from histogram buckets. RED duration is shown as p95 and p99."),
    ]
    panels = []
    for i, (title, expr, unit, color, legend, description) in enumerate(specs):
        panels.append({
            "id": i + 1, "title": title, "description": description, "type": "timeseries",
            "gridPos": {"x": (i % 2) * 12, "y": (i // 2) * 9, "w": 12, "h": 9},
            "datasource": {"type": "prometheus", "uid": "prometheus"},
            "targets": [{"refId": "A", "expr": expr, "legendFormat": legend, "range": True}],
            "fieldConfig": {"defaults": {
                "unit": unit, "min": 0, "decimals": 2,
                "color": {"mode": "fixed", "fixedColor": color},
                "custom": {"drawStyle": "line", "lineWidth": 2, "fillOpacity": 18, "spanNulls": False},
                "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}, {"color": "red", "value": 5 if i == 1 else 1}]},
            }, "overrides": []},
            "options": {"legend": {"displayMode": "table", "placement": "bottom", "calcs": ["lastNotNull", "max"]}, "tooltip": {"mode": "single"}},
        })
    dashboard = {
        "uid": "flask-red", "title": "Flask API / RED Overview", "schemaVersion": 39,
        "version": 1, "editable": True, "tags": ["flask", "RED", "buoi-10"],
        "timezone": "browser", "refresh": "5s", "time": {"from": "now-5m", "to": "now"},
        "panels": panels, "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts", "type": "dashboard"}]},
    }
    target = Path(__file__).parent / "grafana" / "dashboards" / "flask-red.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dashboard, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
