# Đối soát & Phân tích Chi phí Vận hành Cuối đợt (Tuần 4)

- **Sinh viên:** Nguyễn Ngọc Thiện — MSSV: `24110335`
- **Tài khoản thực nghiệm:** AWS Academy Learner Lab (`Account ID: 7994-7890-2057`, Region: `us-east-1`)
- **Thời điểm đối soát:** `27/12/2026 20:51 (UTC+7)` (cuối tuần 4, ngay trước khi dọn dẹp tài nguyên)
- **Ngân sách được cấp (Learner Lab Budget):** `50.00 USD`
- **Chi phí thực tế đã tiêu thụ:** **`0.10 USD` (`Used $0.1 of $50` — chiếm `0.2%` ngân sách)**

---

## 1. Ghi nhận đối soát từ AWS Console & Learner Lab

| Nguồn đối soát | Kết quả ghi nhận thực tế | Ảnh minh chứng |
| :--- | :--- | :--- |
| **AWS Billing & Cost Management (`Bills`)** | Tài khoản Learner Lab (`voclabs`) giới hạn quyền IAM xem chi tiết trang `Billing Console` (`You need permissions: You don't have permission to access billing information for this account`). | [01_aws_billing_bills_permission.jpg](evidence/week4/01_aws_billing_bills_permission.jpg) |
| **AWS Academy Learner Lab Budget Tracker** | Hiển thị chính thức **`Used $0.1 of $50`** (còn dư **`$49.90`** sau toàn bộ 4 tuần triển khai, kiểm thử tải 429, kiểm thử E2E 18/18 và giám sát CloudWatch/SNS). | [02_learner_lab_budget.jpg](evidence/week4/02_learner_lab_budget.jpg) |
| **CloudWatch Billing Alarm (`StudentAPI-Billing-5USD`)** | Đặt ngưỡng cảnh báo ở mức **`> 5.00 USD`** để chống phát sinh chi phí bất thường; thực tế chi phí chỉ `0.10 USD` (thấp hơn 50 lần so với ngưỡng cảnh báo). | *(Đã kiểm chứng ở Tuần 3)* |

---

## 2. Phân tích cấu trúc chi phí theo mô hình Serverless Pay-per-Request (`us-east-1`)

Toàn bộ các dịch vụ trong kiến trúc đều tính phí theo lượng sử dụng thực tế (không tốn chi phí cố định theo giờ cho máy chủ chạy nhàn rỗi):

| Dịch vụ AWS | Chế độ vận hành | Đơn giá tham chiếu (`us-east-1`) | Khối lượng thực tế trong đồ án (4 tuần) | Chi phí ước tính |
| :--- | :--- | :--- | :--- | :--- |
| **Amazon API Gateway (REST API)** | Pay-per-request | `$3.50 / 1 triệu requests` | Vài trăm requests (Postman, Frontend, E2E, 429 test) | `< $0.01` |
| **AWS Lambda (3 hàm Python 3.12)** | Pay-per-invocation & GB-second | `$0.20 / 1 triệu req` + `$0.0000166667 / GB-s` (Free Tier: 1M req & 400k GB-s/tháng) | ~1.000 lượt gọi (CRUD + Authorizer + Stream Processor), thời gian thực thi p95 < 100 ms | `~$0.00` |
| **Amazon DynamoDB (`Students` + 3 GSI)** | **On-Demand** + Streams | `$1.25 / 1 triệu WRU`, `$0.25 / 1 triệu RRU`, `$0.25 / GB-tháng` | Vài chục lượt ghi/đọc, dung lượng < 1 MB, **100% Query (0 Scan)** | `< $0.01` |
| **Amazon S3 (`student-mgmt-frontend-24110335`)** | Static Website Hosting | `$0.023 / GB-tháng` + `$0.0004 / 1.000 GET` | 3 file tĩnh (~10 KB), vài chục lượt tải | `< $0.01` |
| **Amazon CloudWatch** | Dashboard + 3 Alarms + Logs Insights | Dashboard `$3.00 / tháng` (tính theo giờ hoạt động), Alarm `$0.10 / alarm-tháng`, Logs `$0.50 / GB ingest` | 1 Dashboard + 3 Alarms vận hành trong tuần 3–4, dung lượng log < 5 MB | `~$0.08 – $0.10` |
| **Amazon SNS (`student-api-alerts`)** | Email Notification | `$2.00 / 100.000 email` (Free Tier: 1.000 email/tháng) | ~5 email xác nhận & cảnh báo thử nghiệm | `$0.00` |
| **Tổng cộng thực tế (Learner Lab)** | **Serverless 100%** | — | **4 tuần phát triển + kiểm thử + giám sát** | **`$0.10 / $50.00`** |

> **Nhận xét quan trọng:** Phần lớn khoản `$0.10` phát sinh trong tuần 3–4 đến từ **CloudWatch Dashboard và 3 CloudWatch Alarms** (tính phí theo thời gian tồn tại), trong khi toàn bộ tầng xử lý nghiệp vụ (**API Gateway + Lambda + DynamoDB On-Demand + S3 + SNS**) gần như bằng `$0.00` ở lưu lượng phát triển/kiểm thử.

---

## 3. So sánh tối ưu chi phí với kiến trúc truyền thống (Always-On)

| Tiêu chí | Kiến trúc truyền thống (EC2 + RDS 24/7) | Kiến trúc Serverless của đồ án |
| :--- | :--- | :--- |
| **Chi phí cố định khi không có người dùng** | `~$15 – $30 / tháng` (tối thiểu `t3.micro` + `db.t3.micro` chạy 730 giờ/tháng) | **`$0`** cho tầng tính toán & CSDL |
| **Chi phí thực tế cả đợt đồ án** | Tốn lớn ngay cả khi chỉ test vài giờ | **`$0.10`** (`0.2%` ngân sách Learner Lab) |
| **Chống lãng phí RCU khi truy vấn** | Có thể quét toàn bảng nếu thiếu index | Thiết kế **3 GSI (`MajorIndex`, `StatusIndex`, `EntityIndex`) + `FilterExpression`** đảm bảo **Zero-Scan**, chỉ trả tiền cho đúng bản ghi cần đọc |
| **Chống lạm dụng / chi phí đột biến** | Cần tự dựng rate limiter / WAF | **API Gateway Usage Plan** (`rate=5/s, burst=10, quota=1000/day`) + **CloudWatch Billing Alarm (`> $5`)** |

---

## 4. Khuyến nghị tối ưu khi vận hành thực tế & Dọn dẹp cuối kỳ
1. **Giữ CloudWatch Log Retention hợp lý** (ví dụ 7–14 ngày) thay vì lưu vĩnh viễn (`Never expire`) để tránh tích lũy phí lưu trữ log.
2. **Dọn dẹp toàn bộ tài nguyên ngay sau khi hoàn tất quay demo** (đặc biệt là CloudWatch Dashboard và Alarms — nhóm tài nguyên tính phí theo thời gian tồn tại) để đảm bảo chi phí dừng hoàn toàn ở mức `$0.10`, không phát sinh thêm phí tồn đọng.
