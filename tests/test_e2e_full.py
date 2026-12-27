"""
Comprehensive End-to-End (E2E) verification suite for Week 4.
Tests the full live Serverless stack:
  S3 Static Website (HTML/JS/CSS) -> API Gateway (CORS + Lambda Authorizer)
  -> Lambda CRUD -> DynamoDB (Base Table + 3 Zero-Scan GSIs)
and writes a structured JSON report for verification and reporting.

Usage:
  python tests/test_e2e_full.py \
    --api-url https://6rd9hl7qzh.execute-api.us-east-1.amazonaws.com/prod \
    --frontend-url http://student-mgmt-frontend-24110335.s3-website-us-east-1.amazonaws.com \
    --key YOUR_API_KEY \
    --output tests/e2e_report.json
"""

import argparse
import datetime
import json
import time
import urllib.error
import urllib.request


def http_call(method: str, url: str, headers: dict = None, payload: dict = None):
    req_headers = dict(headers or {})
    data = None
    if payload is not None:
        req_headers.setdefault("Content-Type", "application/json")
        data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = raw
            return resp.status, body, resp_headers, elapsed_ms
    except urllib.error.HTTPError as err:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        raw = err.read().decode("utf-8", errors="replace")
        resp_headers = {k.lower(): v for k, v in err.headers.items()}
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = raw
        return err.code, body, resp_headers, elapsed_ms


def record_check(checks: list, check_id: str, category: str, name: str,
                 passed: bool, status_code: int, expected: str,
                 latency_ms: float, request_id: str = None, detail: str = ""):
    checks.append({
        "id": check_id,
        "category": category,
        "name": name,
        "passed": passed,
        "statusCode": status_code,
        "expected": expected,
        "latencyMs": latency_ms,
        "requestId": request_id,
        "detail": detail,
    })
    mark = "PASS" if passed else "FAIL"
    print(f"[{mark}] {check_id} | {name} -> HTTP {status_code} ({latency_ms} ms) {detail}")


def run_e2e(api_url: str, frontend_url: str, api_key: str):
    api = api_url.rstrip("/")
    fe = frontend_url.rstrip("/")
    test_id = f"E2E{int(time.time())}"
    auth_headers = {"x-api-key": api_key}
    checks = []

    # --- 1. Frontend S3 Static Website Hosting ---
    for idx, (path, marker) in enumerate([
        ("/", "Student Management"),
        ("/app.js", "loadStudents"),
        ("/style.css", "body"),
    ], start=1):
        code, body, hdrs, ms = http_call("GET", f"{fe}{path}")
        ok = code == 200 and isinstance(body, str) and (marker.lower() in body.lower())
        record_check(
            checks, f"FE-0{idx}", "Frontend-S3", f"GET S3 {path}",
            ok, code, "200 + content marker", ms,
            request_id=hdrs.get("x-amz-request-id"),
            detail=f"bytes={len(body) if isinstance(body, str) else 0}",
        )

    # --- 2. CORS Preflight ---
    code, _, hdrs, ms = http_call("OPTIONS", f"{api}/students", headers={
        "Origin": fe,
        "Access-Control-Request-Method": "GET",
    })
    acao = hdrs.get("access-control-allow-origin")
    ok = code == 200 and acao is not None
    record_check(
        checks, "CORS-01", "API-CORS", "OPTIONS /students preflight",
        ok, code, "200 + Access-Control-Allow-Origin", ms,
        request_id=hdrs.get("x-amzn-requestid"),
        detail=f"ACAO={acao}",
    )

    # --- 3. Security (Lambda Authorizer) ---
    code, _, hdrs, ms = http_call("GET", f"{api}/students")
    record_check(
        checks, "SEC-01", "Security", "GET /students without API key",
        code in (401, 403), code, "401/403", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    code, _, hdrs, ms = http_call("GET", f"{api}/students", headers={"x-api-key": "invalid-e2e-key"})
    record_check(
        checks, "SEC-02", "Security", "GET /students with invalid API key",
        code == 403, code, "403", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    # --- 4. Validation (400 Bad Request) ---
    code, body, hdrs, ms = http_call("POST", f"{api}/students", headers=auth_headers, payload={
        "studentId": test_id,
        "fullName": "Invalid GPA Student",
        "email": "invalid@student.hcmute.edu.vn",
        "major": "CNTT",
        "gpa": 5.5,
    })
    record_check(
        checks, "VAL-01", "Validation", "POST /students with invalid GPA (5.5)",
        code == 400, code, "400", ms,
        request_id=hdrs.get("x-amzn-requestid"),
        detail=str(body.get("error", "")) if isinstance(body, dict) else "",
    )

    # --- 5. CRUD: Create (201) ---
    code, body, hdrs, ms = http_call("POST", f"{api}/students", headers=auth_headers, payload={
        "studentId": test_id,
        "fullName": "E2E Verification Student",
        "email": f"{test_id.lower()}@student.hcmute.edu.vn",
        "major": "CNTT",
        "status": "ACTIVE",
        "gpa": 3.85,
    })
    record_check(
        checks, "CRUD-01", "CRUD", f"POST /students (create {test_id})",
        code == 201 and isinstance(body, dict) and body.get("studentId") == test_id,
        code, "201", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    # --- 6. CRUD: Duplicate Conflict (409) ---
    code, _, hdrs, ms = http_call("POST", f"{api}/students", headers=auth_headers, payload={
        "studentId": test_id,
        "fullName": "E2E Verification Student",
        "email": f"{test_id.lower()}@student.hcmute.edu.vn",
        "major": "CNTT",
    })
    record_check(
        checks, "CRUD-02", "CRUD", f"POST /students duplicate ({test_id})",
        code == 409, code, "409", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    # --- 7. Zero-Scan GSI Queries (Single + Combined Filter) ---
    gsi_passed = True
    for idx, (query, expected_index) in enumerate([
        ("", "EntityIndex"),
        ("?major=CNTT", "MajorIndex"),
        ("?status=ACTIVE", "StatusIndex"),
        ("?major=CNTT&status=ACTIVE", "MajorIndex"),
    ], start=1):
        code, body, hdrs, ms = http_call("GET", f"{api}/students{query}", headers=auth_headers)
        used = body.get("queryIndex") if isinstance(body, dict) else None
        count = body.get("count") if isinstance(body, dict) else None
        ok = code == 200 and used == expected_index
        if not ok:
            gsi_passed = False
        record_check(
            checks, f"GSI-0{idx}", "Zero-Scan-GSI", f"GET /students{query or ' (all)'}",
            ok, code, f"200 + queryIndex={expected_index}", ms,
            request_id=hdrs.get("x-amzn-requestid"),
            detail=f"queryIndex={used}, count={count}",
        )

    # Verify combined filter excludes non-matching status (CNTT + INACTIVE should not contain our ACTIVE test_id)
    code, body, hdrs, ms = http_call("GET", f"{api}/students?major=CNTT&status=INACTIVE", headers=auth_headers)
    used = body.get("queryIndex") if isinstance(body, dict) else None
    items = body.get("items", []) if isinstance(body, dict) else []
    excluded_ok = code == 200 and used == "MajorIndex" and all(i.get("studentId") != test_id for i in items)
    if not excluded_ok:
        gsi_passed = False
    record_check(
        checks, "GSI-05", "Zero-Scan-GSI", "GET /students?major=CNTT&status=INACTIVE (combined filter)",
        excluded_ok, code, "200 + MajorIndex + excludes ACTIVE test record", ms,
        request_id=hdrs.get("x-amzn-requestid"),
        detail=f"queryIndex={used}, count={len(items)}",
    )

    # --- 8. CRUD: Get by ID (200) ---
    code, body, hdrs, ms = http_call("GET", f"{api}/students/{test_id}", headers=auth_headers)
    record_check(
        checks, "CRUD-03", "CRUD", f"GET /students/{test_id}",
        code == 200 and isinstance(body, dict) and body.get("studentId") == test_id,
        code, "200", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    # --- 9. CRUD: Update (200) ---
    code, body, hdrs, ms = http_call("PUT", f"{api}/students/{test_id}", headers=auth_headers, payload={
        "status": "GRADUATED",
        "gpa": 3.92,
    })
    record_check(
        checks, "CRUD-04", "CRUD", f"PUT /students/{test_id}",
        code == 200 and isinstance(body, dict) and body.get("status") == "GRADUATED",
        code, "200 + status=GRADUATED", ms,
        request_id=hdrs.get("x-amzn-requestid"),
        detail=f"gpa={body.get('gpa') if isinstance(body, dict) else None}",
    )

    # --- 10. CRUD: Delete (200) ---
    code, _, hdrs, ms = http_call("DELETE", f"{api}/students/{test_id}", headers=auth_headers)
    record_check(
        checks, "CRUD-05", "CRUD", f"DELETE /students/{test_id}",
        code == 200, code, "200", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    # --- 11. CRUD: Verify Deleted (404) ---
    code, _, hdrs, ms = http_call("GET", f"{api}/students/{test_id}", headers=auth_headers)
    record_check(
        checks, "CRUD-06", "CRUD", f"GET /students/{test_id} after delete",
        code == 404, code, "404", ms,
        request_id=hdrs.get("x-amzn-requestid"),
    )

    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    avg_latency = round(sum(c["latencyMs"] for c in checks) / total_count, 2)

    return {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "frontendUrl": fe,
        "apiBaseUrl": api,
        "testStudentId": test_id,
        "summary": {
            "totalChecks": total_count,
            "passed": passed_count,
            "failed": total_count - passed_count,
            "passRatePercent": round((passed_count / total_count) * 100, 2),
            "avgLatencyMs": avg_latency,
            "zeroScanVerified": gsi_passed,
        },
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description="Run full Week 4 E2E verification")
    parser.add_argument("--api-url", required=True, help="API Gateway base URL")
    parser.add_argument("--frontend-url", required=True, help="S3 Static Website URL")
    parser.add_argument("--key", required=True, help="Valid API Key")
    parser.add_argument("--output", default="tests/e2e_report.json", help="Output JSON report path")
    args = parser.parse_args()

    report = run_e2e(args.api_url, args.frontend_url, args.key)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    s = report["summary"]
    print(f"\nE2E SUMMARY: {s['passed']}/{s['totalChecks']} passed ({s['passRatePercent']}%), "
          f"avg latency = {s['avgLatencyMs']} ms, Zero-Scan = {s['zeroScanVerified']}")
    print(f"Report saved to {args.output}")
    if s["failed"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
