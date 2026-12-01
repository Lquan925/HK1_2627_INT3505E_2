"""Export a real Grafana-rendered dashboard PNG, no fabricated chart data."""
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


def main():
    end = int(time.time() * 1000)
    params = {"orgId": 1, "from": end - 600000, "to": end, "width": 1600, "height": 820, "kiosk": "", "theme": "dark"}
    url = "http://127.0.0.1:3000/render/d/flask-red/flask-api-red-overview?" + urlencode(params)
    with urlopen(url, timeout=90) as r:
        data = r.read()
    assert data.startswith(b"\x89PNG\r\n\x1a\n"), "Grafana did not return a PNG"
    target = Path(__file__).parent / "reports"
    target.mkdir(exist_ok=True)
    (target / "dashboard.png").write_bytes(data)
    (target / "png-export.json").write_text(json.dumps({"source": "Grafana native /render API with official image renderer", "url": url, "width": 1600, "height": 820, "bytes": len(data)}, indent=2), encoding="utf-8")
    print("PASS: real Grafana dashboard exported:", target / "dashboard.png")


if __name__ == "__main__":
    main()
