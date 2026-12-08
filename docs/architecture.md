# Kiến trúc & Hướng dẫn Triển khai trên AWS Learner Lab

Tài liệu phục vụ **Tuần 1–4** cho đề tài *Student Management REST API with API Gateway, Lambda and DynamoDB* (Region: `us-east-1`, IAM Role duy nhất: `LabRole`).

## 1. Sơ đồ kiến trúc (Architecture Diagram)

```mermaid
flowchart LR
    User["User / Browser"] -->|"Static Web (HTTP)"| S3["Amazon S3<br/>Static Website Hosting"]
    User -->|"REST API + x-api-key"| APIGW["Amazon API Gateway<br/>REST API + Request Validator<br/>+ Usage Plan (Burst/Quota)"]

    APIGW -->|"Validate Key & usageIdentifierKey"| Auth["AWS Lambda<br/>Authorizer (LabRole)"]
    APIGW -->|"Proxy /students, /students/{id}"| CRUD["AWS Lambda<br/>students_api (LabRole)"]

    CRUD -->|"GetItem / PutItem / UpdateItem / DeleteItem / Query (NO Scan)"| DDB["Amazon DynamoDB<br/>Table: Students (On-Demand)<br/>GSIs: MajorIndex, StatusIndex, EntityIndex"]

    DDB -->|"DynamoDB Streams<br/>(NEW_AND_OLD_IMAGES)"| StreamFn["AWS Lambda<br/>stream_processor (LabRole)"]

    Auth -->|"Structured JSON Logs"| CWLogs["CloudWatch Logs"]
    CRUD -->|"Structured JSON Logs"| CWLogs
    StreamFn -->|"Audit JSON Logs"| CWLogs

    CWLogs --> CWDash["CloudWatch Dashboard & Alarms<br/>(Count, Error Rate, p95, DDB Write)"]
    CWDash -->|"Error Spike / Billing Alert"| SNS["Amazon SNS Topic<br/>(Email Notification)"]

    Git["Git Repository"] -->|"Trigger on Change"| Pipeline["AWS CodePipeline<br/>(LabRole)"]
    Pipeline -->|"Build & Test"| CB["AWS CodeBuild<br/>(buildspec.yml)"]
    Pipeline -->|"Manual Approval"| Approve["Approval Stage"]
    Pipeline -->|"Deploy Lambda + S3"| CRUD
```

## 2. Quy chuẩn Tagging & Giới hạn AWS Learner Lab

- **Region:** `us-east-1` (bắt buộc để dùng chung với CloudWatch Billing Alarm).
- **IAM Role:** Chỉ sử dụng `LabRole` có sẵn. **Không** tạo IAM User/Role mới, **không** dùng Cognito.
- **Tags bắt buộc cho mọi resource** (S3, DynamoDB, Lambda, API Gateway, SNS, CodeBuild/CodePipeline):
  - `Project = StudentManagementAPI`
  - `Owner = 24110335`

## 3. Thứ tự triển khai trên AWS Console (Core trước → Nâng cao sau)

### Bước 1: Tạo DynamoDB Table (`Students`) — Core
1. Vào **DynamoDB → Create table**:
   - Table name: `Students`
   - Partition key: `studentId` (`String`)
   - Capacity mode: **On-demand**
   - Tags: `Project=StudentManagementAPI`, `Owner=24110335`
2. Tạo 3 **Global Secondary Indexes (GSI)** (tab *Indexes → Create index*):
   - `MajorIndex`: Partition key `major` (`String`), Sort key `studentId` (`String`)
   - `StatusIndex`: Partition key `status` (`String`), Sort key `studentId` (`String`)
   - `EntityIndex`: Partition key `entityType` (`String`), Sort key `studentId` (`String`)

### Bước 2: Tạo 3 Lambda Functions (Runtime: Python 3.12, Role: `LabRole`)
1. `students-api-crud`:
   - Upload code từ [backend/students_api/lambda_function.py](file:///c:/Users/HP/Documents/DTDM/Do_an_DTDM/backend/students_api/lambda_function.py)
   - Environment variable: `TABLE_NAME = Students`
2. `students-api-authorizer`:
   - Upload code từ [backend/authorizer/lambda_function.py](file:///c:/Users/HP/Documents/DTDM/Do_an_DTDM/backend/authorizer/lambda_function.py)
   - Environment variable: `VALID_API_KEYS = <key-cua-ban>`
3. `students-stream-processor`:
   - Upload code từ [backend/stream_processor/lambda_function.py](file:///c:/Users/HP/Documents/DTDM/Do_an_DTDM/backend/stream_processor/lambda_function.py)
   - Bật **DynamoDB Streams** (`NEW_AND_OLD_IMAGES`) trên bảng `Students` và thêm Trigger nối sang Lambda này.

### Bước 3: Tạo API Gateway (REST API) + Usage Plan + Schema Validator
1. Tạo **REST API** (Regional), tạo resource `/students` và `/students/{studentId}` với methods `GET`, `POST`, `PUT`, `DELETE`, `OPTIONS` (Lambda Proxy Integration → `students-api-crud`, bật CORS).
2. **Authorizer:** Tạo Lambda Authorizer (`REQUEST` hoặc `TOKEN`, header `x-api-key`) trỏ tới `students-api-authorizer`, gắn vào các method (trừ `OPTIONS`).
3. **Request Validator:** Tạo Model JSON Schema cho `POST /students` và `PUT /students/{studentId}` (tham chiếu `docs/openapi.yaml`) và bật *Validate body*.
4. **API Key & Usage Plan:**
   - Tạo API Key (trùng giá trị trong `VALID_API_KEYS`).
   - Tạo Usage Plan với **Rate**, **Burst**, và **Quota** (ví dụ: Rate `5 req/s`, Burst `10`, Quota `1000/day`) để test `429 Too Many Requests`.
   - Deploy API lên stage `prod`.

### Bước 4: Deploy Static Frontend lên S3
1. Tạo S3 bucket (ví dụ `student-mgmt-frontend-24110335`), tắt *Block all public access* và bật **Static website hosting** (`index.html`).
2. Thêm Bucket Policy cho phép `s3:GetObject` công khai.
3. Upload các file trong `frontend/` (`index.html`, `app.js`, `style.css`).

### Bước 5: Observability (CloudWatch Dashboard, Alarms, SNS) & Billing Alarm
1. Tạo **SNS Topic** (`student-api-alerts`) và Subscribe email của bạn (nhớ bấm Confirm trong email).
2. Tạo **CloudWatch Dashboard** (`StudentAPI-Dashboard`) gồm 4 widgets:
   - API Gateway `Count` (Request count)
   - API Gateway `4XXError` & `5XXError` (Error rate)
   - Lambda `Duration` với statistic `p95`
   - DynamoDB `ConsumedWriteCapacityUnits`
3. Tạo **CloudWatch Alarm**:
   - Alarm khi Lambda `Errors > 3` trong 1 phút → gửi tới SNS Topic.
   - **Billing Alarm** (chỉ có ở `us-east-1`): `EstimatedCharges > 5 USD` → gửi tới SNS Topic.

### Bước 6: CI/CD (CodeBuild + CodePipeline dùng `LabRole`)
1. Dùng file [buildspec.yml](file:///c:/Users/HP/Documents/DTDM/Do_an_DTDM/buildspec.yml) ở thư mục gốc.
2. Tạo CodeBuild Project dùng Service Role = `LabRole`, gắn các biến môi trường `LAMBDA_CRUD_NAME`, `LAMBDA_AUTH_NAME`, `LAMBDA_STREAM_NAME`, `FRONTEND_BUCKET`, `API_BASE_URL`, `API_KEY`.
3. Tạo CodePipeline (dùng `LabRole`): `Source` → `Build & Unit Test` → `Manual Approval` → `Deploy & API Assertions`.
