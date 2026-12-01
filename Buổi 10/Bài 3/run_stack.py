"""Run native Flask, Prometheus and Grafana with controlled demonstration traffic."""
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from build_dashboard import build

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".runtime"


def ready(url):
    for _ in range(60):
        try:
            with urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(1)
    raise RuntimeError("Not ready: " + url)


def traffic(stop):
    start = time.monotonic()
    n = 0
    while not stop.is_set():
        phase = (time.monotonic() - start) % 240
        fail = 30 <= phase < 150 and n % 5 == 0
        try:
            with urlopen("http://127.0.0.1:5010/api/work?fail=" + str(int(fail)), timeout=3) as r:
                r.read()
        except (HTTPError, URLError, TimeoutError):
            pass
        n += 1
        stop.wait(0.1)


def main():
    build()
    STATE.mkdir(exist_ok=True)
    tools = Path(os.environ.get("BAI3_TOOLS", "D:/CodexTemp/Bai3Monitoring"))
    prom = tools / "prometheus-3.5.0.windows-amd64" / "prometheus.exe"
    grafana = tools / "grafana-12.3.0"
    if not prom.is_file() or not (grafana / "bin" / "grafana.exe").is_file():
        raise SystemExit("Missing portable tools; see README.md")
    env = dict(os.environ)
    # Windows SQLite in Grafana requires an ASCII runtime path on this PC.
    config_copy = tools / "config"
    shutil.copytree(ROOT / "grafana", config_copy, dirs_exist_ok=True)
    (config_copy / "provisioning/plugins").mkdir(exist_ok=True)
    (tools / "data").mkdir(exist_ok=True)
    env.update(GF_PATHS_PROVISIONING=str(config_copy / "provisioning"), GF_PATHS_DATA=str(tools / "data"), GF_PATHS_LOGS=str(tools / "logs"), GF_PATHS_PLUGINS=str(tools / "plugins"), DASHBOARD_DIR=str(config_copy / "dashboards"))
    password = STATE / "admin-password.txt"
    if not password.exists():
        password.write_text(secrets.token_urlsafe(24), encoding="utf-8")
    env["GF_SECURITY_ADMIN_PASSWORD"] = password.read_text(encoding="utf-8")
    commands = [
        ("flask", [sys.executable, "-X", "utf8", "-B", "-c", "import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[1]+'/app.py',run_name='__main__')", str(ROOT)], "http://127.0.0.1:5010/health"),
        ("prometheus", [str(prom), "--config.file=" + str(ROOT / "prometheus/prometheus.yml"), "--storage.tsdb.path=" + str(STATE / "prometheus-data"), "--web.listen-address=127.0.0.1:9090", "--storage.tsdb.retention.time=2d"], "http://127.0.0.1:9090/-/ready"),
        ("grafana", [str(grafana / "bin/grafana.exe"), "server", "--homepath=" + str(grafana), "--config=" + str(config_copy / "grafana.ini")], "http://127.0.0.1:3000/api/health"),
    ]
    processes, logs = [], []
    stop = threading.Event()
    try:
        for name, command, url in commands:
            log = (STATE / (name + ".log")).open("w", encoding="utf-8")
            logs.append(log)
            p = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            processes.append(p)
            ready(url)
            print(name + " ready: " + url, flush=True)
        (STATE / "processes.json").write_text(json.dumps({"runner": os.getpid(), "children": [p.pid for p in processes]}), encoding="utf-8")
        threading.Thread(target=traffic, args=(stop,), daemon=True).start()
        print("Dashboard: http://127.0.0.1:3000/d/flask-red/flask-api-red-overview", flush=True)
        print("Traffic: 30s healthy, 120s with 20% demo 5xx, 90s recovery. Ctrl+C stops all services.", flush=True)
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        raise RuntimeError("Service exited; check .runtime/*.log")
    except KeyboardInterrupt:
        print("Stopping services.")
    finally:
        stop.set()
        for p in reversed(processes):
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=15)
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
