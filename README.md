# Student Management Serverless REST API

Đồ án môn **Điện toán Đám mây (Cloud Computing)** — Đợt 2 HK1 2026–2027 (HCMUTE)  
- **Sinh viên thực hiện:** Nguyễn Ngọc Thiện — MSSV: `24110335`  
- **Giảng viên hướng dẫn:** Huỳnh Xuân Phụng  
- **Môi trường triển khai:** AWS Academy Learner Lab (`Account ID: 7994-7890-2057`, Region: `us-east-1`, IAM Role: `LabRole`)

---

## Video Demo Cuối Kỳ (07:49 — ≤ 10 phút)

- **Link xem trực tiếp (Google Drive):** [Xem Video Demo Hệ thống Serverless (07:49)](https://drive.google.com/file/d/1OHwTa9pSqnePJWYcbG6fYVX_R4vWjCmf/view?usp=drive_link)
- **Kịch bản thuyết trình:** [docs/demo_script.md](docs/demo_script.md)
- **Nội dung demo:** Kiến trúc tổng quan → Frontend S3 CRUD & lọc 3 GSI Zero-Scan + lọc kết hợp → Đồng bộ tức thời DynamoDB → Kiểm thử E2E tự động (`18/18 PASS`) & Rate-limit `429` Exponential Backoff → CloudWatch Dashboard, Log Analytics 3 Lambda, 3 Alarms & SNS → GitHub Actions CI/CD & Đối soát chi phí cuối đợt (`$0.10 / $50`).

---

## Sơ đồ Kiến trúc Hệ thống

![AWS Serverless Architecture Diagram](docs/architecture_diagram.png)

Chi tiết thiết kế xem tại [docs/architecture.md](docs/architecture.md) và đặc tả API tại [docs/openapi.yaml](docs/openapi.yaml).

---

## Thiết kế DynamoDB (`Students` — On-Demand, Zero-Scan 100%)

| Thành phần | Partition Key | Sort Key | Truy vấn phục vụ |
| :--- | :--- | :--- | :--- |
| **Base Table** | `studentId` (S) | — | `GET /students/{id}`, `POST`, `PUT`, `DELETE` |
| **GSI 1: `MajorIndex`** | `major` (S) | `studentId` (S) | `GET /students?major=CNTT` và lọc kết hợp `?major=CNTT&status=ACTIVE` (`Query` + `FilterExpression`) |
| **GSI 2: `StatusIndex`** | `status` (S) | `studentId` (S) | `GET /students?status=ACTIVE` |
| **GSI 3: `EntityIndex`** | `entityType` (S) | `studentId` (S) | `GET /students` (không filter — thay thế hoàn toàn `Scan`) |

---

## Cấu trúc Thư mục

- [backend/students_api/lambda_function.py](backend/students_api/lambda_function.py): Lambda CRUD (`/students`, `/students/{studentId}`) Python 3.12 + `boto3`, 100% `GetItem`/`PutItem`/`UpdateItem`/`DeleteItem`/`Query` (0 `Scan`), Structured JSON Logging.
- [backend/authorizer/lambda_function.py](backend/authorizer/lambda_function.py): Lambda Token Authorizer xác thực `x-api-key` và trả về `usageIdentifierKey` gắn với API Gateway Usage Plan (`5 req/s`, `burst 10`, `1.000 req/day`).
- [backend/stream_processor/lambda_function.py](backend/stream_processor/lambda_function.py): Lambda nhận sự kiện DynamoDB Streams (`INSERT`/`MODIFY`/`REMOVE`) ghi audit log JSON.
- [frontend/](frontend/index.html): Giao diện quản lý sinh viên tĩnh (HTML/CSS/JS) host trên Amazon S3 Static Website Hosting.
- [tests/](tests/):
  - [test_lambdas_local.py](tests/test_lambdas_local.py): 10 unit tests offline cho cả 3 hàm Lambda (chạy tự động trong GitHub Actions).
  - [test_api_assertions.py](tests/test_api_assertions.py): Bộ assertion kiểm chứng API live (CRUD + Auth + 3 GSI).
  - [test_e2e_full.py](tests/test_e2e_full.py) & [e2e_report.json](tests/e2e_report.json): Kiểm thử End-to-End toàn bộ stack (`18/18 PASS`, `Zero-Scan = True`).
  - [test_429_backoff.py](tests/test_429_backoff.py) & [429_report.json](tests/429_report.json): Kiểm thử Rate-limit `429 Too Many Requests` và phục hồi bằng Exponential Backoff + Jitter.
  - [postman_collection.json](tests/postman_collection.json) & [postman_environment.json](tests/postman_environment.json): Bộ test Postman 11 requests.
- [docs/](docs/):
  - [architecture.md](docs/architecture.md), [architecture_diagram.png](docs/architecture_diagram.png), [openapi.yaml](docs/openapi.yaml)
  - [cloudwatch_dashboard.json](docs/cloudwatch_dashboard.json), [logs_insights_queries.md](docs/logs_insights_queries.md)
  - [cost_analysis.md](docs/cost_analysis.md): Đối soát chi phí cuối đợt (**`$0.10 / $50.00`** — `0.2%` ngân sách Learner Lab).
  - Báo cáo tiến độ 4 tuần: [Tuần 1](docs/Bao_cao_tuan_1_24110335.docx), [Tuần 2](docs/Bao_cao_tuan_2_24110335.docx), [Tuần 3](docs/Bao_cao_tuan_3_24110335.docx), [Tuần 4](docs/Bao_cao_tuan_4_24110335.docx) & bằng chứng console trong [docs/evidence/](docs/evidence/).

---

## Hướng dẫn Sử dụng & Kiểm thử

### 1. Chạy Unit Test Offline (không cần tài khoản AWS)
```bash
python tests/test_lambdas_local.py
```
Kết quả mong đợi: `Ran 10 tests ... OK` (kiểm chứng đầy đủ CRUD, validation `400`, conflict `409`, not-found `404`, Authorizer allow/deny, DynamoDB Streams audit, và Zero-Scan GSI bao gồm lọc kết hợp `major + status`).

### 2. Sử dụng Frontend Web
1. Mở [frontend/index.html](frontend/index.html) (hoặc URL S3 Static Website Hosting sau khi triển khai).
2. Nhập **API Base URL** (dạng `https://<api-id>.execute-api.us-east-1.amazonaws.com/prod`) và **x-api-key** → nhấn **Save Config**.
3. Thực hiện thêm/sửa/xóa sinh viên và lọc theo ngành (`MajorIndex`), trạng thái (`StatusIndex`), lọc kết hợp (`MajorIndex` + `FilterExpression`) hoặc tải toàn bộ (`EntityIndex`).

### 3. Kiểm thử API bằng Postman hoặc Script Live
- **Postman:** Import [tests/postman_collection.json](tests/postman_collection.json) và [tests/postman_environment.json](tests/postman_environment.json), cập nhật biến `baseUrl` và `apiKey` rồi bấm **Run Collection**.
- **Script E2E toàn hệ thống (18 checks):**
  ```bash
  python tests/test_e2e_full.py \
    --api-url "https://<api-id>.execute-api.us-east-1.amazonaws.com/prod" \
    --frontend-url "http://<s3-bucket>.s3-website-us-east-1.amazonaws.com" \
    --key "<YOUR_API_KEY>"
  ```
- **Script kiểm thử Rate Limiting `429` + Exponential Backoff:**
  ```bash
  python tests/test_429_backoff.py \
    --url "https://<api-id>.execute-api.us-east-1.amazonaws.com/prod" \
    --key "<YOUR_API_KEY>" \
    --burst 30 --concurrency 15
  ```

---

## Quy tắc AWS Learner Lab & Dọn dẹp Cuối kỳ
- Region cố định: `us-east-1`
- IAM Role: Chỉ dùng `LabRole` (không tạo IAM Role/User mới)
- Gắn Tag cho mọi tài nguyên: `Project=StudentManagementAPI`, `Owner=24110335`
- Toàn bộ tài nguyên AWS (CloudWatch, SNS, API Gateway, Lambda, DynamoDB, S3) đã được đối soát chi phí (`$0.10 / $50`) và dọn dẹp sạch sau khi hoàn tất quay video demo; ảnh xác nhận lưu tại [docs/evidence/week4/](docs/evidence/week4/).
