# Xác nhận Dọn dẹp Toàn bộ Tài nguyên AWS Cuối kỳ (Tuần 4)

- **Sinh viên thực hiện:** Nguyễn Ngọc Thiện — MSSV: `24110335`
- **Tài khoản AWS:** AWS Academy Learner Lab (`Account ID: 7994-7890-2057`, Region: `us-east-1`)
- **Thời gian thực hiện dọn dẹp:** `29/12/2026, 08:54 – 09:28 (UTC+7)` (sau khi đã hoàn tất E2E 18/18, quay Video Demo `07:49`, và đối soát chi phí cuối đợt `$0.10 / $50`)
- **Trạng thái cuối cùng:** Đã xóa sạch **100% tài nguyên của đồ án** (`Project=StudentManagementAPI`, `Owner=24110335`); chỉ giữ nguyên các tài nguyên mặc định của môi trường AWS Academy Learner Lab (`LabRole`, `Redshift*`, `RoleCreationFunction`, `ModLabRole`, `MainMonitoringFunction`).

---

## Bảng đối chiếu dọn dẹp theo từng dịch vụ AWS

| STT | Dịch vụ AWS | Tài nguyên của đồ án đã xóa | Trạng thái xác nhận trên Console | Ảnh bằng chứng |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **CloudWatch Alarms** | `StudentAPI-4XX-ErrorSpike`, `StudentAPI-Lambda-Errors`, `StudentAPI-Billing-5USD` (3 alarms) | `Alarms (0)` — *Alarms were successfully deleted* | [03_cleanup_cloudwatch_alarms_empty.jpg](evidence/week4/03_cleanup_cloudwatch_alarms_empty.jpg) |
| 2 | **CloudWatch Dashboards** | `StudentAPI-Dashboard` (1 dashboard) | `Custom Dashboards (0)` — *No dashboards* | [04_cleanup_cloudwatch_dashboards_empty.jpg](evidence/week4/04_cleanup_cloudwatch_dashboards_empty.jpg) |
| 3 | **CloudWatch Log Groups** | `/aws/lambda/students-api-crud`, `/aws/lambda/students-api-authorizer`, `/aws/lambda/students-stream-processor` (3 log groups) | Đã xóa sạch 3/3 log group của đồ án (chỉ còn 3 log group mặc định của Learner Lab) | [05_cleanup_cloudwatch_loggroups_deleted.jpg](evidence/week4/05_cleanup_cloudwatch_loggroups_deleted.jpg) |
| 4 | **Amazon SNS Subscriptions** | Email subscription `thien060906@gmail.com` | *Subscription deleted successfully* (chỉ còn 2 subscription `RedshiftSNS` mặc định của Lab) | [06_cleanup_sns_subscription_deleted.jpg](evidence/week4/06_cleanup_sns_subscription_deleted.jpg) |
| 5 | **Amazon SNS Topics** | `student-api-alerts` (1 topic) | *Topic student-api-alerts deleted successfully* (chỉ còn `RedshiftSNS` mặc định của Lab) | [07_cleanup_sns_topic_deleted.jpg](evidence/week4/07_cleanup_sns_topic_deleted.jpg) |
| 6 | **API Gateway Usage Plans** | `StudentApiUsagePlan` (`ko0bwf`) sau khi gỡ liên kết stage `6rd9hl7qzh:prod` | `Usage plans (0/0)` — *Successfully deleted usage plan* | [08_cleanup_apigw_usageplan_empty.jpg](evidence/week4/08_cleanup_apigw_usageplan_empty.jpg) |
| 7 | **API Gateway API Keys** | `StudentApiKey-24110335` | `API keys (0)` — *Successfully removed 'StudentApiKey-24110335'* | [09_cleanup_apigw_apikeys_empty.jpg](evidence/week4/09_cleanup_apigw_apikeys_empty.jpg) |
| 8 | **API Gateway REST APIs** | `StudentManagementAPI` (`6rd9hl7qzh`, stage `prod`) | `APIs (0/0)` — *Successfully deleted API 'StudentManagementAPI'* | [10_cleanup_apigw_apis_empty.jpg](evidence/week4/10_cleanup_apigw_apis_empty.jpg) |
| 9 | **AWS Lambda Functions** | `students-api-crud`, `students-api-authorizer`, `students-stream-processor` (3 functions + DynamoDB Stream trigger) | *Successfully deleted 3 functions* (chỉ còn 5 hàm mặc định của Learner Lab) | [11_cleanup_lambda_3functions_deleted.jpg](evidence/week4/11_cleanup_lambda_3functions_deleted.jpg) |
| 10 | **Amazon DynamoDB Tables** | Bảng `Students` (kèm 3 GSI: `MajorIndex`, `StatusIndex`, `EntityIndex` & DynamoDB Streams, không tạo backup) | `Tables (0)` — *You have no tables in this account in this AWS Region* | [12_cleanup_dynamodb_tables_empty.jpg](evidence/week4/12_cleanup_dynamodb_tables_empty.jpg) |
| 11 | **Amazon S3 Buckets** | `student-mgmt-frontend-24110335`, `student-api-source-24110335`, `codepipeline-us-east-1-53a13fbd0060-4bc8-bea9-6f5e65b882d7` (3 buckets) | `General purpose buckets (0)` — *No buckets* | [13_cleanup_s3_buckets_empty.jpg](evidence/week4/13_cleanup_s3_buckets_empty.jpg) |

---

## Xác nhận sau dọn dẹp
- Không còn bất kỳ tài nguyên tính phí theo giờ hay lưu trữ nào tồn đọng từ đồ án.
- Phiên AWS Academy Learner Lab đã được kết thúc (**End Lab**).
- Pipeline GitHub Actions ([.github/workflows/ci.yml](../.github/workflows/ci.yml)) chuyển job `live-api-assertions` sang chế độ chạy thủ công (`workflow_dispatch`) sau khi hạ tầng AWS đã thu hồi, trong khi job `unit-tests-and-package` (`10/10` unit tests + đóng gói artifacts) tiếp tục chạy xanh tự động trên mỗi lần push.
