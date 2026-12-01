# Bài 3 — Flask exporter → Prometheus thật → Grafana RED

Đã triển khai và chạy thực tế trên Windows, không giả lập scrape hoặc vẽ lại
dashboard. `prometheus_flask_exporter` xuất `/metrics`, Prometheus 3.5.0 scrape
mỗi 5 giây, Grafana OSS 12.3.0 truy vấn Prometheus và nạp dashboard/alert từ file.

**Ảnh nộp bài:** [reports/dashboard.png](reports/dashboard.png).
Đây là PNG do API `/render` của Grafana xuất bằng image renderer chính thức.

## Chạy trên máy hiện tại

Stack có thể vẫn đang chạy từ lần kiểm chứng. Mở:

- Dashboard: http://127.0.0.1:3000/d/flask-red/flask-api-red-overview
- Prometheus targets: http://127.0.0.1:9090/targets
- Metrics Flask: http://127.0.0.1:5010/metrics
- Alert rules: http://127.0.0.1:3000/alerting/list

Nếu chưa chạy, mở PowerShell:

```powershell
cd 'C:\Lquan925\Buổi 10\Bài 3'
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Giữ terminal này mở; Ctrl+C dừng ba dịch vụ. Trong terminal thứ hai, kiểm tra
và xuất lại ảnh khi stack đang chạy:

```powershell
cd 'C:\Lquan925\Buổi 10\Bài 3'
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Verify
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Export
```

Nếu stack được chạy nền bởi công cụ, dừng bằng:
`powershell -NoProfile -ExecutionPolicy Bypass -File .\stop.ps1`.
Script chỉ dừng các PID đã ghi nhận và còn mang đường dẫn của runtime bài này.

Khi vừa khởi động, chờ ít nhất 30 giây để có nhiều điểm scrape cho `rate()`.
Để xem cả đợt lỗi và hồi phục trên dashboard, để chạy khoảng 4–5 phút rồi xuất PNG.
`-ExecutionPolicy Bypass` chỉ áp dụng tiến trình PowerShell đang chạy script,
không đổi cấu hình chính sách của hệ thống.

## Bốn panel RED

RED có ba nhóm Rate, Errors, Duration. Bài yêu cầu bốn panel nên Duration được
tách thành p95 và p99:

| Panel | Ý nghĩa | PromQL |
|---|---|---|
| R / Request rate | Request mỗi giây | `sum(rate(flask_http_request_total{job="flask-api"}[1m]))` |
| E / Server error ratio | Tỷ lệ HTTP 5xx trên tổng request, đơn vị % | `100 * ((sum(rate(flask_http_request_total{job="flask-api",status=~"5.."}[1m])) or vector(0)) / clamp_min(sum(rate(flask_http_request_total{job="flask-api"}[1m])), 0.001))` |
| D / Latency p95 | 95% request có độ trễ thấp hơn giá trị này | `histogram_quantile(0.95, sum by (le) (rate(flask_http_request_duration_seconds_bucket{job="flask-api"}[1m])))` |
| D / Latency p99 | Độ trễ phần đuôi, percentile 99 | Như p95, thay `0.95` bằng `0.99` |

Các quantile được ước lượng từ histogram buckets; không phải số đo percentile
chính xác trên từng request. `/health` và các lần scrape `/metrics` không được
tính vào lưu lượng API. Nhóm histogram theo tên endpoint để tránh label cardinality
tăng theo ID/URL động. Truy vấn này tính **server errors 5xx**, không tính 4xx.

## Một alert rule

File: `grafana/provisioning/alerting/red-alert.yml`.

- Tên: **Flask API - 5xx error ratio above 5 percent**.
- Điều kiện: panel Errors > 5% liên tục trong **1 phút**.
- Đánh giá mỗi 10 giây, dùng rate window 1 phút.
- Trạng thái bình thường → Pending → Alerting/Firing → Normal khi hồi phục.
- Rule được liên kết với dashboard UID `flask-red`, panel 2.
- Notification chỉ gửi tới webhook **local** `/demo/alerts`, không gửi email hay
  dữ liệu ra ngoài. Event thực tế lưu trong `.runtime/alert-events.jsonl`.

`run_stack.py` tự tạo traffic khoảng 4–5 request/giây vào `/api/work`:
30 giây thành công → 120 giây có khoảng 20% lỗi 500 chủ động → 90 giây hồi phục,
lặp chu kỳ 4 phút. Độ trễ ngẫu nhiên 20–160 ms. Đây là workload **demo có chủ ý**
để kiểm thử hệ thống quan sát, không phải lỗi ngẫu nhiên của ứng dụng.

## Cấu trúc và bằng chứng

```text
app.py                          Flask + PrometheusMetrics
requirements.txt
prometheus/prometheus.yml       Job scrape Flask, 5s
grafana/dashboards/flask-red.json
grafana/provisioning/           Datasource, dashboard provider, alert, local receiver
grafana/grafana.ini
build_dashboard.py              Sinh JSON dashboard từ PromQL
run_stack.py, start.ps1         Chạy ba dịch vụ và traffic demo
verify_stack.py                 Kiểm chứng API thật, lưu bằng chứng
export_dashboard.py             Gọi API render, kiểm tra chữ ký PNG
download-tools.ps1              Tải binary portable chính thức
reports/dashboard.png           PNG để nộp
reports/metrics.txt             Metrics thực tế
reports/prometheus-targets.json Target health UP, last scrape
reports/promql-results.json     Kết quả truy vấn của bốn panel
reports/grafana-alert-rule.json Rule được nạp thực tế
reports/grafana-alert-state.json Trạng thái alert tại lúc kiểm chứng
reports/png-export.json         URL render và khoảng thời gian xuất ảnh
```

## Cài lại trên Windows khác

Cần Python 3.11+, Windows tar và ổ có vài GB dung lượng trống. Dùng đường dẫn
**không dấu** cho runtime Grafana vì SQLite của bản Windows gặp lỗi với đường
dẫn tiếng Việt trên máy này. Đã đặt runtime ngoài repo ở
`D:\CodexTemp\Bai3Monitoring` để tránh làm đầy ổ C. Các binary, database, mật khẩu
admin và log không được commit. Tất cả dịch vụ chỉ bind loopback.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\download-tools.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Nếu không có ổ D, truyền `-ToolsDir 'C:\Temp\Bai3Monitoring'` cho script tải và
đặt `$env:BAI3_TOOLS='C:\Temp\Bai3Monitoring'` trước khi chạy `start.ps1`.
Máy hiện tại có Python portable trong thư mục tạm để chạy nhanh; nếu thư mục tạm
bị dọn, dùng cách tạo `.venv` ở trên.

Grafana cho phép xem dashboard không đăng nhập trong môi trường local. Tài khoản
admin dùng password ngẫu nhiên lưu tại `.runtime/admin-password.txt` khi cần xem
hoặc chỉnh cấu hình quản trị. Không đưa file này vào Git. Cấu hình này dành cho
bài thực hành local, chưa phải cấu hình triển khai public.

PNG dùng plugin Grafana Image Renderer 3.12.9 đã kiểm thử trên Windows. Phương thức
plugin này đã bị Grafana đánh dấu deprecated; khi triển khai hệ thống mới nên dùng
image renderer service được hỗ trợ. Binary/plugin được tải từ nguồn chính thức,
pin phiên bản để tái lập bài thực hành.

Tài liệu: [Flask exporter](https://github.com/rycus86/prometheus_flask_exporter),
[Prometheus](https://prometheus.io/docs/prometheus/latest/getting_started/),
[Grafana provisioning](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/file-provisioning/),
[Grafana image rendering](https://grafana.com/docs/grafana/latest/setup-grafana/image-rendering/).
