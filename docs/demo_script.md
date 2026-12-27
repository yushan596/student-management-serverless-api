# Kịch bản Quay Video Demo Cuối Kỳ (Thời lượng mục tiêu: 8–9 phút, ≤ 10 phút)

- **Sinh viên:** Nguyễn Ngọc Thiện — MSSV: `24110335`
- **Đề tài:** Student Management Serverless REST API (AWS `us-east-1`)
- **Repository:** `https://github.com/yushan596/student-management-serverless-api`
- **Frontend URL:** `http://student-mgmt-frontend-24110335.s3-website-us-east-1.amazonaws.com`
- **API Base URL:** `https://6rd9hl7qzh.execute-api.us-east-1.amazonaws.com/prod`

---

## Chuẩn bị trước khi quay
Mở sẵn 5 tab trình duyệt (zoom 110%–125%, độ phân giải 1080p) và 1 cửa sổ Terminal:
1. **Tab 1:** Sơ đồ kiến trúc (`docs/architecture_diagram.png`) và trang chủ repo GitHub.
2. **Tab 2:** Frontend trên S3 Static Website Hosting (đã lưu sẵn `API Base URL` và `x-api-key`).
3. **Tab 3:** AWS Console — API Gateway, Lambda (3 hàm), DynamoDB (`Students` + 3 GSI).
4. **Tab 4:** AWS Console — CloudWatch Dashboard (`StudentAPI-Dashboard`), Logs Insights (dán sẵn query), CloudWatch Alarms & SNS (`student-api-alerts`).
5. **Tab 5:** GitHub Actions (workflow xanh) & AWS Billing / Learner Lab Credits.
6. **Terminal:** Mở sẵn tại thư mục gốc repo `Do_an_DTDM`.

---

## Phân đoạn chi tiết

| Phân đoạn | Thời gian | Màn hình | Thao tác & Nội dung trình bày |
| :--- | :---: | :--- | :--- |
| **1. Mở đầu & Kiến trúc** | `0:00 – 1:00` | Tab 1 | Giới thiệu sinh viên, đề tài, mục tiêu Serverless trên AWS `us-east-1`. Chỉ nhanh luồng trên sơ đồ: S3 Static Web → API Gateway (Lambda Authorizer + Usage Plan) → Lambda CRUD → DynamoDB On-Demand (3 GSI Zero-Scan) → DynamoDB Streams → Stream Processor → CloudWatch / SNS. |
| **2. Frontend CRUD & Zero-Scan GSI** | `1:00 – 3:30` | Tab 2 → Tab 3 | Trên Frontend S3: tạo mới 1 sinh viên (`POST`), lọc theo `Major` (`MajorIndex`), lọc theo `Status` (`StatusIndex`), tải tất cả (`EntityIndex`), cập nhật GPA/trạng thái (`PUT`), xóa (`DELETE`). Mở nhanh DynamoDB `Students` F5 để chứng minh dữ liệu đồng bộ tức thời, 100% dùng `Query` (0 `Scan`). |
| **3. E2E Automation & 429 Backoff** | `3:30 – 5:30` | Terminal | Chạy `python tests/test_e2e_full.py ...` chứng minh 16/16 check PASS (S3, CORS, 401/403, 400, 201, 409, 3 GSI, 200, 404). Mở `tests/429_report.json` (hoặc chạy `test_429_backoff.py`) giải thích Usage Plan chặn `429 Too Many Requests` và client tự phục hồi `200 OK` bằng Exponential Backoff + Jitter. |
| **4. Giám sát (CloudWatch + Logs + SNS)** | `5:30 – 7:30` | Tab 4 | Mở Dashboard `StudentAPI-Dashboard` (4 nhóm widget dữ liệu thật). Chạy query Logs Insights tổng hợp Structured JSON Logs từ đủ 3 hàm Lambda và biểu đồ Zero-Scan GSI. Mở 3 CloudWatch Alarms (`4XX-ErrorSpike`, `Lambda-Errors`, `Billing-5USD`) và SNS Topic `student-api-alerts` (Confirmed). |
| **5. CI/CD, Chi phí & Kết luận** | `7:30 – 8:30` | Tab 5 | Mở GitHub Actions (unit test chạy xanh tự động, giải thích Learner Lab khóa IAM CodeBuild). Mở AWS Billing / Learner Lab Budget minh họa chi phí thấp nhờ Serverless pay-per-request. Kết luận & cảm ơn GVHD. |

---

## Kiểm tra sau khi quay
- Tổng thời lượng video **≤ 10:00**.
- Âm thanh rõ, hình ảnh 1080p không mờ chữ.
- Upload lên YouTube (*Không công khai / Unlisted*) hoặc Google Drive (*Bất kỳ ai có liên kết đều xem được*) và dán link vào `README.md` + Báo cáo tuần 4.
