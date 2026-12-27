# KỊCH BẢN QUAY VIDEO DEMO CUỐI KỲ (Mục tiêu: 8 – 9 phút, bắt buộc ≤ 10 phút)

- **Sinh viên:** Nguyễn Ngọc Thiện — MSSV: `24110335`
- **Đề tài:** Student Management Serverless REST API (AWS `us-east-1`)
- **Repository:** `https://github.com/yushan596/student-management-serverless-api`

---

## CHUẨN BỊ TRƯỚC KHI BẤM RECORD (Sắp xếp đúng thứ tự Tab từ trái → phải)

Mở sẵn **9 tab trình duyệt** theo đúng thứ tự dưới đây + **1 cửa sổ PowerShell/CMD** (đứng tại `c:\Users\HP\Documents\DTDM\Do_an_DTDM`):

1. **Tab 1 — Sơ đồ kiến trúc:** Mở `docs/architecture_diagram.png`
2. **Tab 2 — Frontend S3:** `http://student-mgmt-frontend-24110335.s3-website-us-east-1.amazonaws.com`
   - *Note:* Đã lưu sẵn `API Base URL` + `x-api-key`, đã bấm `Ctrl + Shift + R` xóa cache, và **đã xóa sinh viên `DEMO01` cũ** (nếu còn) để bảng sạch đẹp.
3. **Tab 3 — DynamoDB:** Vào bảng `Students` → bấm sẵn nút đen **`Explore table items`** (để mở sẵn danh sách bản ghi, lát chỉ việc bấm **`Run`** để làm mới!).
4. **Tab 4 — CloudWatch Dashboard:** `StudentAPI-Dashboard` (chọn `1h`, có thể đổi `UTC timezone` → `Local timezone`).
5. **Tab 5 — CloudWatch Log Analytics:** Đã mở sẵn **2 tab Query** kế nhau:
   - `Query 1`: chọn đủ **3 Log Groups** (`/aws/lambda/students-api-crud`, `/aws/lambda/students-api-authorizer`, `/aws/lambda/students-stream-processor`), giữ nguyên dòng 1 `SOURCE ... |`, dán sẵn Query 1 bên dưới.
   - `Query 2`: chọn `/aws/lambda/students-api-crud` (hoặc cả 3), giữ nguyên dòng 1 `SOURCE ... |`, dán sẵn Query 2 bên dưới.
6. **Tab 6 — CloudWatch Alarms:** `Alarms → All alarms` (hiện đủ 3 Alarm: `4XX-ErrorSpike`, `Lambda-Errors`, `Billing-5USD`).
7. **Tab 7 — Amazon SNS:** `Topics → student-api-alerts` (hiện Subscription trạng thái `Confirmed`).
8. **Tab 8 — GitHub Actions:** Repo GitHub → tab **`Actions`** (hiện workflow xanh mới nhất).
9. **Tab 9 — AWS Academy Learner Lab:** Tab Vocareum hiện thanh ngân sách **`Used $0.1 of $50`** *(KHÔNG mở trang AWS Billing `Bills` vì bị khóa quyền `You need permissions`)*.
10. **Cửa sổ PowerShell/CMD:** Gõ `cls` cho sạch màn hình, chạy thử trước 2 lệnh bên dưới để lưu sẵn trong lịch sử (lúc quay chỉ việc bấm mũi tên lên `↑` Enter).

### 2 lệnh chạy sẵn ở Phần 3 (Copy-Paste)
```powershell
# Lệnh 1: E2E full stack (18/18 PASS)
python tests/test_e2e_full.py --api-url "https://6rd9hl7qzh.execute-api.us-east-1.amazonaws.com/prod" --frontend-url "http://student-mgmt-frontend-24110335.s3-website-us-east-1.amazonaws.com" --key "StudentApiKey-24110335-Prod2026"

# Lệnh 2: Test 429 + Exponential Backoff (xuất ra file tạm để không ghi đè tests/429_report.json tuần 3)
python tests/test_429_backoff.py --url "https://6rd9hl7qzh.execute-api.us-east-1.amazonaws.com/prod" --key "StudentApiKey-24110335-Prod2026" --burst 30 --concurrency 15 --report "$env:TEMP\429_demo.json"
```

### 2 câu Query dán sẵn ở Phần 4b (Giữ nguyên dòng 1 `SOURCE ... |`)
```sql
-- Query 1: Structured JSON Logs cả 3 hàm Lambda
fields @timestamp, @logStream, level, action, requestId, studentId, indexUsed, allowed
| filter ispresent(action)
| sort @timestamp desc
| limit 30
```
```sql
-- Query 2: Thống kê Zero-Scan GSI
fields action, indexUsed
| filter action = "LIST_STUDENTS"
| stats count() as queryCount by indexUsed
| sort queryCount desc
```

---

## LỜI THOẠI & THAO TÁC CHI TIẾT TỪNG PHẦN

### PHẦN 1: Mở đầu & Kiến trúc hệ thống (~1 phút)
> **[Màn hình: Tab 1 — Sơ đồ kiến trúc]**

- **Nói:**
  "Em chào thầy. Em là **Nguyễn Ngọc Thiện**, MSSV **24110335**. Hôm nay em xin demo tổng thể đồ án **Student Management Serverless REST API** triển khai trên AWS vùng **us-east-1**."
- **[Thao tác: Rê chuột lần lượt từ trái sang phải trên sơ đồ]**
- **Nói:**
  "Hệ thống sử dụng hoàn toàn kiến trúc Serverless gồm 4 lớp:
  1. **Frontend** tĩnh host trên **Amazon S3 Static Website Hosting**.
  2. **API Gateway** tiếp nhận REST API, tích hợp **Lambda Authorizer** xác thực `x-api-key` và **Usage Plan** giới hạn lưu lượng.
  3. **3 hàm AWS Lambda** (Python 3.12): `students-api-crud` xử lý CRUD, `students-api-authorizer` kiểm tra quyền, và `students-stream-processor` nhận sự kiện từ **DynamoDB Streams** ghi audit log.
  4. **DynamoDB** bảng `Students` chế độ **On-Demand** với 3 GSI (`MajorIndex`, `StatusIndex`, `EntityIndex`) đảm bảo **100% dùng Query, 0 Scan**, kết hợp giám sát **CloudWatch** và cảnh báo **SNS**."

---

### PHẦN 2: Demo Frontend S3 CRUD, Lọc 3 GSI & Đồng bộ DynamoDB (~2,5 phút)
> **[Chuyển sang Tab 2 — Frontend S3]**

- **Nói:**
  "Đầu tiên em demo trực tiếp trên giao diện Frontend host trên S3. Em đã cấu hình sẵn API Gateway stage `prod` và `x-api-key`."
- **[Thao tác 1 — Thêm sinh viên (`POST`):** Nhập `ID = DEMO01`, `Name = Nguyen Van Demo`, `Email = demo01@student.hcmute.edu.vn`, `Major = CNTT`, `Status = ACTIVE`, `GPA = 3.8` → bấm **Save Student**]
- **Nói:**
  "Em tạo mới sinh viên `DEMO01` ngành `CNTT`, trạng thái `ACTIVE`, GPA `3.8`. API `POST /students` trả về `201 Created` và danh sách bên dưới cập nhật ngay."
- **[Thao tác 2 — Demo lọc đủ 3 GSI + lọc kết hợp (NHỚ ĐÚNG THỨ TỰ NÀY!):]**
  1. Nhập Major = `CNTT`, Status = `All` → bấm **Load / Filter** → *chỉ dòng xanh: `Index used: MajorIndex`*.
  2. Giữ Major = `CNTT`, đổi Status = `INACTIVE` → bấm **Load / Filter** → *ra 0 sinh viên, vẫn `Index used: MajorIndex`*.
  3. **Xóa trắng chữ `CNTT` ở ô Major**, đổi Status = `ACTIVE` → bấm **Load / Filter** → *chỉ dòng xanh đổi sang `Index used: StatusIndex`*.
  4. Để trống cả Major và Status = `All` → bấm **Load / Filter** → *chỉ dòng xanh: `Index used: EntityIndex`*.
- **Nói:**
  "Khi lọc theo ngành `CNTT`, hệ thống truy vấn qua **`MajorIndex`**. Khi kết hợp thêm trạng thái `INACTIVE`, backend vẫn dùng `Query` trên `MajorIndex` kèm `FilterExpression` nên trả về đúng 0 bản ghi mà không dùng `Scan`. Khi xóa ô ngành và chỉ lọc theo trạng thái `ACTIVE`, hệ thống chuyển sang dùng **`StatusIndex`**. Còn khi tải toàn bộ danh sách, hệ thống dùng **`EntityIndex`** — đảm bảo 100% Zero-Scan."
- **[Thao tác 3 — Cập nhật (`PUT`):** Bấm **Edit** dòng `DEMO01` → đổi GPA thành `3.95`, Status thành `GRADUATED` → bấm **Save Student**]
- **Nói:**
  "Em cập nhật `DEMO01` lên GPA `3.95` và trạng thái `GRADUATED` qua `PUT /students/DEMO01`."
- **[Thao tác 4 — Kiểm tra đồng bộ DynamoDB:** Chuyển sang **Tab 3 (DynamoDB — trang Explore items)** → bấm nút **`Run`** (hoặc icon Refresh)]
- **Nói:**
  "Chuyển sang bảng DynamoDB `Students` ở màn hình Explore items, bấm làm mới là thấy ngay bản ghi `DEMO01` với GPA `3.95` và `GRADUATED` đã được cập nhật tức thời."
- **[Thao tác 5 — Xóa (`DELETE`):** Quay lại **Tab 2 (Frontend)** → bấm **Delete** dòng `DEMO01` → xác nhận]
- **Nói:**
  "Cuối cùng em xóa bản ghi `DEMO01` qua `DELETE /students/DEMO01`, dữ liệu biến mất khỏi bảng ngay lập tức."

---

### PHẦN 3: Demo Kiểm thử E2E Tự động (18/18) & 429 Backoff (~2 phút)
> **[Chuyển sang cửa sổ PowerShell / CMD]**

- **[Thao tác 1:** Bấm `↑` chạy **Lệnh 1 (`test_e2e_full.py`)** — trong lúc chờ ~15 giây nó chạy 18 dòng `[PASS]`, cứ nói bình tĩnh theo dòng chạy]
- **Nói:**
  "Tiếp theo em chạy script kiểm thử End-to-End tự động `test_e2e_full.py` để kiểm tra toàn bộ 18 trường hợp trực tiếp trên hệ thống live:
  - Tải 3 file tĩnh từ S3 (`index.html`, `app.js`, `style.css`) trả `200 OK` và kiểm tra CORS preflight.
  - Kiểm tra bảo mật Lambda Authorizer: thiếu API Key trả **`401`**, sai API Key bị chặn **`403`**.
  - Kiểm tra validation: gửi GPA `5.5` không hợp lệ trả **`400 Bad Request`**.
  - Thực hiện đủ vòng CRUD: tạo mới **`201`**, trùng ID trả **`409`**, kiểm chứng đủ 3 GSI + lọc kết hợp, sửa **`200`**, xóa **`200`** và kiểm tra lại sau xóa trả **`404`**.
  Kết quả đạt **18/18 PASS (100%)**, `Zero-Scan = True`, và xuất file báo cáo `tests/e2e_report.json`."
- **[Thao tác 2:** Bấm `↑` chạy **Lệnh 2 (`test_429_backoff.py ... --report "$env:TEMP\429_demo.json"`)**]
- **Nói:**
  "Tiếp theo là kiểm thử chống quá tải **429 Too Many Requests**. Usage Plan đang giới hạn **5 request/giây** và **burst 10**. Khi em bắn đồng thời **30 request trên 15 luồng**, các request vượt ngưỡng bị API Gateway chặn bằng mã **`429`**. Nhờ thuật toán **Exponential Backoff kết hợp Jitter** phía client tự chờ và thử lại, toàn bộ **30/30 request** cuối cùng đều phục hồi về **`200 OK`**, không có lỗi nào còn sót."

---

### PHẦN 4: Giám sát CloudWatch, Log Analytics & Cảnh báo SNS (~2 phút)
> **[Chuyển sang Tab 4 — CloudWatch Dashboard `StudentAPI-Dashboard`]**

- **[Thao tác 1:** Bấm nút **Refresh** (icon mũi tên xoay tròn cạnh khung giờ) để cập nhật dữ liệu vừa chạy E2E]
- **Nói:**
  "Về giám sát vận hành, đây là **CloudWatch Dashboard `StudentAPI-Dashboard`** hiển thị 4 nhóm chỉ số thật vừa phát sinh từ đợt kiểm thử:
  1. Tổng số Request vào API Gateway.
  2. Số lượng và tỷ lệ lỗi `4XX` / `5XX` (có lỗi `4XX` từ các test bảo mật & 429, còn `5XX = 0`).
  3. Độ trễ `p95` của 3 hàm Lambda.
  4. Thông lượng ghi/đọc của bảng DynamoDB `Students`."
- **[Thao tác 2:** Chuyển sang **Tab 5 — CloudWatch Log Analytics** → ở tab **`Query 1`** bấm nút đen **`Run`**]
- **Nói:**
  "Trong **Log Analytics**, em truy vấn đồng thời cả 3 Log Group của `students-api-crud`, `students-api-authorizer` và `students-stream-processor`. Nhờ ghi **Structured JSON Logs**, hệ thống tự tách rõ các cột `level`, `action`, `requestId`, `studentId`, `indexUsed`, bao gồm cả sự kiện `DDB_STREAM_INSERT/MODIFY/REMOVE` từ DynamoDB Streams."
- **[Thao tác 3:** Bấm sang tab **`Query 2`** kế bên → bấm nút đen **`Run`**]
- **Nói:**
  "Chạy truy vấn thống kê `indexUsed`, toàn bộ yêu cầu `LIST_STUDENTS` đều phân bổ vào 3 GSI (`EntityIndex`, `MajorIndex`, `StatusIndex`), chứng minh **Zero-Scan 100%**."
- **[Thao tác 4:** Chuyển nhanh qua **Tab 6 (CloudWatch Alarms)** rồi **Tab 7 (SNS Topic `student-api-alerts`)**]
- **Nói:**
  "Về cảnh báo chủ động, em đã tạo 3 CloudWatch Alarms giám sát đột biến lỗi `4XX`, lỗi `Lambda`, và ngưỡng chi phí `Billing > 5 USD`, kết nối tới **SNS Topic `student-api-alerts`** với email cá nhân đã **`Confirmed`**. Tuần 3 em đã kiểm chứng thực tế alarm `4XX` chuyển sang `In alarm` và nhận được email cảnh báo từ AWS."

---

### PHẦN 5: CI/CD, Đối soát Chi phí cuối đợt & Kết luận (~1 phút)
> **[Chuyển sang Tab 8 — GitHub Actions]**

- **Nói:**
  "Về CI/CD, do môi trường Learner Lab khóa quyền IAM tạo CodeBuild và CodePipeline, em duy trì **GitHub Actions** tự động chạy bộ 10 unit test cho cả 3 hàm Lambda mỗi khi push code, toàn bộ đều chạy xanh."
- **[Thao tác:** Chuyển sang **Tab 9 — AWS Academy Learner Lab** → rê chuột vào dòng **`Used $0.1 of $50`** ở phía trên]
- **Nói:**
  "Cuối cùng về đối soát chi phí, do tài khoản Learner Lab khóa quyền truy cập trang AWS Billing Console, em đối soát trực tiếp qua thanh ngân sách của AWS Academy Learner Lab. Sau toàn bộ 4 tuần phát triển, kiểm thử và giám sát, chi phí thực tế chỉ tiêu đúng **0,1 USD trên tổng ngân sách 50 USD** — tức chỉ **0,2%** ngân sách (thấp hơn rất nhiều so với ngưỡng cảnh báo 5 USD đã đặt), chứng minh hiệu quả tiết kiệm vượt trội của kiến trúc Serverless pay-per-request."
- **Kết thúc:**
  "Sau khi hoàn tất video demo, em sẽ tiến hành dọn dẹp sạch toàn bộ tài nguyên trên AWS và đính kèm ảnh xác nhận vào báo cáo tuần 4. Phần trình bày của em đến đây là hết. Em cảm ơn thầy đã theo dõi!"
