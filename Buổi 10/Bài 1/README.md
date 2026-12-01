# Bài 1: Dockerfile và GitHub Actions cho Flask API

API trả về JSON, được đóng gói bằng Docker và chạy bằng Gunicorn ở cổng `8000`.
Workflow build image, chạy container để kiểm tra API, sau đó push image lên GitHub
Container Registry (GHCR). Tag image là **đầy đủ 40 ký tự git SHA** của commit.

## Vị trí file trong repo hiện tại

Gốc repo Git là `C:\Lquan925`, tương ứng repo
`Lquan925/HK1_2627_INT3505E_2`:

```text
.github/
  workflows/
    flask-docker.yml
Buổi 10/
  Bài 1/
    app.py
    requirements.txt
    Dockerfile
    .dockerignore
    .gitignore
    smoke_test.py
    README.md
```

GitHub chỉ nhận workflow nằm trong `.github/workflows` **ở gốc repo**.
Đường dẫn `context` và `file` trong workflow đã trỏ đến `Buổi 10/Bài 1`.

## Chạy thử bằng Docker

Cần cài và khởi động Docker Desktop ở chế độ Linux containers.
Mở PowerShell tại `C:\Lquan925\Buổi 10\Bài 1`:

```powershell
$commitSha = git rev-parse HEAD
docker build -t "flask-api:$commitSha" .
docker run --rm -p 8000:8000 "flask-api:$commitSha"
```

Mở terminal khác để gọi API:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod 'http://localhost:8000/api/hello?name=Quan'
```

Kết quả JSON tương ứng:

```json
{"status":"ok"}
```

```json
{"message":"Hello, Quan!"}
```

Nếu có Python, có thể chạy `python smoke_test.py` trong khi container đang chạy.
Nhấn `Ctrl+C` tại terminal chạy container để dừng.

## Workflow hoạt động thế nào?

1. Tự chạy khi push hoặc mở/cập nhật pull request có thay đổi mã bài 1 hay workflow;
   cũng có thể chạy thủ công bằng `workflow_dispatch`.
2. Checkout mã nguồn và tạo tên image `ghcr.io/<owner>/<repo>/flask-api:<git-sha>`.
   Owner/repo được chuyển thành chữ thường để hợp lệ với Docker registry.
3. Dùng Docker Buildx build và nạp image vào Docker trên runner Ubuntu.
4. Khởi động container và kiểm tra HTTP status, JSON, health endpoint và lời chào.
5. Nếu kiểm tra thành công và đang chạy trên nhánh mặc định (repo hiện tại là `main`),
   đăng nhập GHCR bằng `GITHUB_TOKEN`, rồi push đúng image đã kiểm tra.
   Pull request và các nhánh khác chỉ build và kiểm tra.
6. Ghi tên image vào phần Summary của workflow, in log và dọn container.

Không cần tài khoản Docker Hub hoặc tự tạo secret. Workflow khai báo
`contents: read` và `packages: write` để đọc mã và xuất bản image lên GHCR.

## Đưa lên GitHub và nộp bài

Chạy tại **gốc repo** `C:\Lquan925`:

```powershell
git add -- '.github/workflows/flask-docker.yml' 'Buổi 10/Bài 1'
git commit -m "Add Flask Docker API and SHA-tagged GitHub Actions workflow"
git push origin main
```

Mở repo trên GitHub → **Actions** → **Flask Docker CI** và kiểm tra lần chạy màu xanh.
Nếu cần chạy lại thủ công: **Run workflow** → chọn `main` → **Run workflow**.
Mở trang tài khoản GitHub → **Packages** để xem image và tag SHA.

Với repo hiện tại, image có dạng:

```text
ghcr.io/lquan925/hk1_2627_int3505e_2/flask-api:<40-ký-tự-SHA>
```

Nộp link file workflow và link lần chạy thành công:

- Workflow: https://github.com/Lquan925/HK1_2627_INT3505E_2/blob/main/.github/workflows/flask-docker.yml
- Các lần chạy: https://github.com/Lquan925/HK1_2627_INT3505E_2/actions/workflows/flask-docker.yml

Nếu dùng repo cá nhân khác, giữ nguyên cấu trúc thư mục trên; tên image tự cập nhật
theo repo và nhánh mặc định tự được nhận diện. Nếu chuyển mã API lên gốc repo mới,
sửa `context` thành `.` và `file` thành `./Dockerfile`, đồng thời sửa đường dẫn
`smoke_test.py` và các bộ lọc `paths` trong workflow.

Tham khảo: [GitHub — Publishing Docker images](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images).
