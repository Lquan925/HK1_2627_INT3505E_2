# Bài 2 — Auth + CRUD và bốn lớp bảo vệ

## Nguồn mã

Đã rà các thư mục buổi học trong repo. `Buổi 6` chỉ có `openapi.yaml` và
`SecurityAudit.md`, không có mã Python API. Mã gần nhất có CRUD và endpoint login
là `Buổi 8/lab1/lab08-starter/app.py` và `models.py`.

Bài này sao chép, mở rộng hai file đó, giữ CRUD **sách** và schema dữ liệu cũ.
Login demo trả token cố định của bản gốc được thay bằng JWT có chữ ký, hạn sử dụng
và middleware bảo vệ CRUD. Kiểm tra quyền sở hữu được thêm theo vấn đề BOLA nêu ở
SecurityAudit của Buổi 6. Mã các buổi cũ không bị sửa.

## Bốn lớp bảo vệ

| Lớp | Cài đặt | Bằng chứng đã chạy bằng curl |
|---|---|---|
| Auth và phân quyền | JWT HS256; access 15 phút, refresh 24 giờ; kiểm tra owner cho CRUD | Thiếu/sai/hết hạn token: 401; đọc/sửa/xóa sách người khác: 403 |
| Talisman | CSP `default-src 'none'`, `frame-ancestors 'none'`, nosniff, DENY, no-referrer | Response `/health` có đủ headers; response lỗi cũng được gắn headers |
| Flask-Limiter | Login 5 request/phút/IP; các route khác mặc định 60 request/phút/IP | Login lần thứ 6: 429, `Retry-After`, `X-RateLimit-Remaining: 0` |
| Input validation | Marshmallow: kiểu, trường bắt buộc, độ dài, khoảng giá trị, không nhận trường lạ; body tối đa 16 KiB | Dữ liệu sai: 400; sai Content-Type: 415; body quá lớn: 413; DB không bị thêm bản ghi |

Validation không thay thế authentication: các request thử validation đều mang
access token hợp lệ để chứng minh chúng bị chặn bởi dữ liệu đầu vào.

## Chạy lại nhanh trên máy hiện tại

Mở PowerShell:

```powershell
cd 'C:\Lquan925\Buổi 10\Bài 2'
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -Verify
```

Script tự khởi động server tại cổng trống trên loopback, dùng SQLite tạm,
gọi **curl.exe thật**, kiểm tra kết quả và tắt server. Không cần mở terminal thứ hai.
Log được ghi vào [reports/curl-results.txt](reports/curl-results.txt).
JWT trong log được che; mật khẩu trong các lệnh là tài khoản demo công khai.
Tham số `-ExecutionPolicy Bypass` chỉ áp dụng cho tiến trình PowerShell này để
chạy script cục bộ đã có trong bài; không thay đổi chính sách của hệ thống.

`run.ps1` ưu tiên Python trong `.venv`, tiếp theo là Python trong PATH, cuối cùng
là Python portable đã chuẩn bị trong thư mục tạm của máy hiện tại. Thư mục tạm có
thể bị hệ điều hành dọn; cách cài Python thông thường nằm bên dưới.

Để tự gọi từng endpoint, chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

Server nghe ở `http://127.0.0.1:5000`. Nhấn Ctrl+C để dừng.

## Cài đặt trên máy khác có Python 3.11+

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe verify_curl.py
# Hoặc chạy server để gọi API thủ công:
.\.venv\Scripts\python.exe app.py --demo --http
```

Tài khoản chỉ bật khi có `--demo`: `lab / StrongLab123!` và
`bob / StrongBob123!`. Dữ liệu server thủ công lưu trong `instance/books.db`.
Mỗi lần chạy bộ kiểm chứng dùng DB riêng, nên không phải xóa DB hoặc chờ reset
rate limit để chạy lại.

## Curl thủ công trên PowerShell

Giữ server ở terminal thứ nhất. Terminal thứ hai:

```powershell
$base = 'http://127.0.0.1:5000'

# 1. Talisman: tìm Content-Security-Policy, X-Content-Type-Options,
# X-Frame-Options và Referrer-Policy trong response.
curl.exe -i "$base/health"

# 2. Auth: thiếu token phải trả 401.
curl.exe -i "$base/books"

# Ghi JSON vào file UTF-8 để tránh lỗi escape JSON giữa các bản PowerShell.
$utf8 = New-Object System.Text.UTF8Encoding($false)
$loginFile = Join-Path $env:TEMP 'bai2-login.json'
[IO.File]::WriteAllText($loginFile, '{"user":"lab","pwd":"StrongLab123!"}', $utf8)
$loginResult = curl.exe -sS "$base/auth/login" -H 'Content-Type: application/json' --data-binary "@$loginFile"
$accessToken = ($loginResult | ConvertFrom-Json).access_token
curl.exe -i "$base/books" -H "Authorization: Bearer $accessToken"

# 3. Validation: thiếu title, với token hợp lệ, phải trả 400.
$badFile = Join-Path $env:TEMP 'bai2-invalid.json'
[IO.File]::WriteAllText($badFile, '{"author":"Quan"}', $utf8)
curl.exe -i "$base/books" -H "Authorization: Bearer $accessToken" -H 'Content-Type: application/json' --data-binary "@$badFile"

# CRUD hợp lệ: tạo sách trả 201.
$bookFile = Join-Path $env:TEMP 'bai2-book.json'
[IO.File]::WriteAllText($bookFile, '{"title":"API Security","author":"Quan","year":2026}', $utf8)
curl.exe -i "$base/books" -H "Authorization: Bearer $accessToken" -H 'Content-Type: application/json' --data-binary "@$bookFile"

# 4. Limiter: tổng cộng chỉ được login 5 lần/phút/IP (tính cả login trên).
$wrongFile = Join-Path $env:TEMP 'bai2-wrong-login.json'
[IO.File]::WriteAllText($wrongFile, '{"user":"lab","pwd":"wrong"}', $utf8)
1..6 | ForEach-Object {
    curl.exe -i "$base/auth/login" -H 'Content-Type: application/json' --data-binary "@$wrongFile"
}
```

Cuối vòng lặp phải có 429 kèm `Retry-After`. Nếu đang bị rate limit khi thử lại
thủ công, chờ theo header hoặc khởi động lại server demo.

## Endpoint

| Method | Path | Yêu cầu |
|---|---|---|
| GET | `/health` | Public |
| POST | `/auth/login` | JSON `user`, `pwd` |
| POST | `/auth/refresh` | Bearer refresh token |
| GET, POST | `/books` | Bearer access token; danh sách chỉ gồm sách của mình |
| GET, PUT, DELETE | `/books/{id}` | Bearer access token và phải là chủ sách |

`title`, `author` bắt buộc, 1–200 ký tự, không được chỉ có khoảng trắng.
`year` tùy chọn: integer 1450–2100 hoặc null; không nhận string/bool.
`isbn` tùy chọn: đúng 13 chữ số hoặc null; không trùng với sách đã có.
PUT thay thế toàn bộ dữ liệu đầu vào; ISBN/year bị bỏ qua sẽ trở về null.

## Phạm vi demo và bằng chứng

HTTP được bật rõ ràng bằng `--http` chỉ để gọi curl trên máy local.
Mặc định Talisman chuyển HTTP sang HTTPS. HSTS chỉ được gửi khi kết nối HTTPS;
bộ kiểm chứng kiểm tra thêm redirect 302 và HSTS bằng Flask test client và ghi
rõ điều này trong log. Các request curl của bốn lớp chạy bằng HTTP thật trên
loopback, không mô phỏng response.

Limiter dùng `memory://` cho demo một process. Khi triển khai nhiều worker cần
cấu hình backend dùng chung, ví dụ Redis qua `RATELIMIT_STORAGE_URI` và cài extra
`Flask-Limiter[redis]`. JWT secret mặc định được sinh ngẫu nhiên mỗi lần khởi động;
đặt `JWT_SECRET_KEY` riêng và ổn định khi cần giữ token qua các lần khởi động.
Không bật tài khoản demo khi triển khai. Có thể cấu hình tài khoản riêng qua
`LAB_USER` và `LAB_PASSWORD`; mật khẩu được băm trong bộ nhớ trước khi kiểm tra.

Log curl có cả happy path CRUD: create 201 → read 200 → update 200 → delete 204
→ read 404, và các trường hợp token hết hạn/sai loại, truy cập chéo người dùng,
ISBN trùng, JSON lỗi, trường không cho phép, sai Content-Type và payload quá lớn.

Tài liệu thư viện: [Talisman](https://github.com/GoogleCloudPlatform/flask-talisman),
[Flask-Limiter](https://flask-limiter.readthedocs.io/en/stable/),
[PyJWT](https://pyjwt.readthedocs.io/en/stable/usage.html).
