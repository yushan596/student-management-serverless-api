# CloudWatch Logs Insights Queries (Week 3)

Select all **3 Lambda Log Groups** simultaneously in **CloudWatch → Logs → Logs Insights** (`us-east-1`):
- `/aws/lambda/students-api-crud`
- `/aws/lambda/students-api-authorizer`
- `/aws/lambda/students-stream-processor`

## Query 1: Unified Structured JSON Logs across all 3 Lambda Functions
Verifies structured JSON fields (`level`, `action`, `requestId`, `studentId`, `indexUsed`, `allowed`) including CRUD operations, Authorizer checks, and DynamoDB Streams audit events (`DDB_STREAM_INSERT`, `DDB_STREAM_MODIFY`, `DDB_STREAM_REMOVE`):

```sql
fields @timestamp, @logStream, level, action, requestId, studentId, indexUsed, allowed
| filter ispresent(action)
| sort @timestamp desc
| limit 30
```

## Query 2: Prove Zero-Scan GSI Usage Breakdown
Aggregates all `LIST_STUDENTS` queries by `indexUsed` (`EntityIndex`, `MajorIndex`, `StatusIndex` — zero `Scan`):

```sql
fields action, indexUsed
| filter action = "LIST_STUDENTS"
| stats count() as queryCount by indexUsed
| sort queryCount desc
```

## Query 3: DynamoDB Streams Audit Log Verification
Filters audit events emitted by `students-stream-processor`:

```sql
fields @timestamp, action, studentId, eventID, requestId
| filter action like /^DDB_STREAM_/
| sort @timestamp desc
| limit 20
```
