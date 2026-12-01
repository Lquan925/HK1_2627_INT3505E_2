"""Save evidence from actual Prometheus and Grafana APIs."""
import base64
import json
import math
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from build_dashboard import RATE, ERROR, latency

ROOT = Path(__file__).resolve().parent


def get(url, auth=False):
    req = Request(url)
    if auth:
        password = (ROOT / ".runtime/admin-password.txt").read_text(encoding="utf-8")
        req.add_header("Authorization", "Basic " + base64.b64encode(("admin:" + password).encode()).decode())
    with urlopen(req, timeout=10) as r:
        return json.load(r)


def main():
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    targets = get("http://127.0.0.1:9090/api/v1/targets")
    assert targets["data"]["activeTargets"][0]["health"] == "up"
    results = {}
    for name, expr in [("up", 'up{job="flask-api"}'), ("rate", RATE), ("error_percent", ERROR), ("p95", latency(0.95)), ("p99", latency(0.99))]:
        data = get("http://127.0.0.1:9090/api/v1/query?" + urlencode({"query": expr}))
        assert data["status"] == "success" and data["data"]["result"], name
        assert all(math.isfinite(float(row["value"][1])) for row in data["data"]["result"]), name
        results[name] = data
    assert float(results["up"]["data"]["result"][0]["value"][1]) == 1
    dashboard = get("http://127.0.0.1:3000/api/dashboards/uid/flask-red")
    assert len(dashboard["dashboard"]["panels"]) == 4
    rule = get("http://127.0.0.1:3000/api/v1/provisioning/alert-rules/flask-high-error-rate", True)
    assert rule["for"] == "1m" and rule["condition"] == "C"
    states = get("http://127.0.0.1:3000/api/prometheus/grafana/api/v1/rules", True)
    with urlopen("http://127.0.0.1:5010/metrics") as r:
        (reports / "metrics.txt").write_bytes(r.read())
    for name, data in [("prometheus-targets", targets), ("promql-results", results), ("grafana-alert-rule", rule), ("grafana-alert-state", states)]:
        (reports / (name + ".json")).write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("PASS: target UP; four RED queries have data; four Grafana panels and one alert rule exist.")
    print(json.dumps({k: v["data"]["result"][0]["value"][1] for k, v in results.items()}, indent=2))
    print("Alert states:", json.dumps(states))


if __name__ == "__main__":
    main()
