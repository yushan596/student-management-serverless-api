# Student Management Serverless REST API

Đồ án Cloud Computing — Đợt 2 HK1 2026–2027 (GVHD: Huỳnh Xuân Phụng)

## Cấu trúc thư mục

- [backend/students_api/lambda_function.py](backend/students_api/lambda_function.py): Lambda CRUD (`/students`, `/students/{studentId}`) dùng Python 3.12 + `boto3`, 100% dùng `GetItem`/`PutItem`/`UpdateItem`/`DeleteItem`/`Query` (không dùng `Scan`).
- [backend/authorizer/lambda_function.py](backend/authorizer/lambda_function.py): Lambda Authorizer kiểm tra API Key & trả về `usageIdentifierKey` cho throttling theo user.
- [backend/stream_processor/lambda_function.py](backend/stream_processor/lambda_function.py): Lambda xử lý DynamoDB Streams ghi audit log JSON.
- [frontend/](frontend/index.html): Static website host trên S3 Static Website Hosting.
- [docs/openapi.yaml](docs/openapi.yaml): Tài liệu OpenAPI 3.0.
- [tests/test_429_backoff.py](tests/test_429_backoff.py): Script test lỗi `429 Too Many Requests` và cơ chế exponential backoff retry.

## Thiết kế DynamoDB (`Students` - On-Demand)

| Thành phần | Partition Key | Sort Key | Mục đích |
| :--- | :--- | :--- | :--- |
| **Base Table** | `studentId` (S) | - | `GET /students/{id}`, `PUT`, `DELETE` |
| **GSI 1: `MajorIndex`** | `major` (S) | `studentId` (S) | `GET /students?major=CNTT` |
| **GSI 2: `StatusIndex`** | `status` (S) | `studentId` (S) | `GET /students?status=ACTIVE` |
| **GSI 3: `EntityIndex`** | `entityType` (S) | `studentId` (S) | `GET /students` (không filter, tránh `Scan`) |

## Quy tắc AWS Learner Lab
- Region cố định: `us-east-1`
- IAM Role: Chỉ dùng `LabRole` (không tạo IAM Role/User mới)
- Gắn Tag cho mọi resource: `Project=StudentManagementAPI`, `Owner=24110335`
