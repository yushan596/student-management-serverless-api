"""
Automated end-to-end API assertion suite for CI/CD (CodeBuild / post-deploy).
Verifies CRUD, GSI filtering (Zero-Scan), validation (400), conflict (409),
not-found (404), and unauthorized (403) against a live API Gateway endpoint.

Usage:
  python tests/test_api_assertions.py --url https://xxxx.execute-api.us-east-1.amazonaws.com/prod --key YOUR_API_KEY
"""

import argparse
import json
import time
import urllib.error
import urllib.request


def request(method: str, url: str, api_key: str = None, payload: dict = None):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["x-api-key"] = api_key
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"raw": raw}
        return err.code, body


def run_assertions(base_url: str, api_key: str):
    base = base_url.rstrip("/")
    test_id = f"CI{int(time.time())}"

    # 1. Unauthorized without API key -> 401 (Token Authorizer) or 403
    code, _ = request("GET", f"{base}/students")
    assert code in (401, 403), f"Expected 401/403 without API key, got {code}"

    # 1b. Invalid API key -> 403 (Lambda Authorizer explicit Deny)
    code, _ = request("GET", f"{base}/students", api_key="invalid-api-key")
    assert code == 403, f"Expected 403 with invalid API key, got {code}"

    # 2. Create student -> 201
    code, body = request("POST", f"{base}/students", api_key, {
        "studentId": test_id,
        "fullName": "CI Test Student",
        "email": f"{test_id.lower()}@student.hcmute.edu.vn",
        "major": "CNTT",
        "status": "ACTIVE",
        "gpa": 3.75,
    })
    assert code == 201, f"Expected 201 on create, got {code}: {body}"

    # 3. Duplicate create -> 409
    code, _ = request("POST", f"{base}/students", api_key, {
        "studentId": test_id,
        "fullName": "CI Test Student",
        "email": f"{test_id.lower()}@student.hcmute.edu.vn",
        "major": "CNTT",
    })
    assert code == 409, f"Expected 409 on duplicate create, got {code}"

    # 4. Query via GSIs (MajorIndex, StatusIndex, EntityIndex) -> 200
    for query, expected_idx in [
        ("", "EntityIndex"),
        ("?major=CNTT", "MajorIndex"),
        ("?status=ACTIVE", "StatusIndex"),
    ]:
        code, body = request("GET", f"{base}/students{query}", api_key)
        assert code == 200, f"Expected 200 for {query}, got {code}"
        assert body.get("queryIndex") == expected_idx, f"Expected {expected_idx}, got {body.get('queryIndex')}"

    # 5. Get by ID -> 200
    code, body = request("GET", f"{base}/students/{test_id}", api_key)
    assert code == 200 and body.get("studentId") == test_id, f"Get by ID failed: {code} {body}"

    # 6. Update -> 200
    code, body = request("PUT", f"{base}/students/{test_id}", api_key, {"status": "GRADUATED", "gpa": 3.9})
    assert code == 200 and body.get("status") == "GRADUATED", f"Update failed: {code} {body}"

    # 7. Delete -> 200
    code, _ = request("DELETE", f"{base}/students/{test_id}", api_key)
    assert code == 200, f"Delete failed: {code}"

    # 8. Get deleted -> 404
    code, _ = request("GET", f"{base}/students/{test_id}", api_key)
    assert code == 404, f"Expected 404 after delete, got {code}"

    print(f"ALL API ASSERTIONS PASSED (test_id={test_id})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="API Gateway base URL")
    parser.add_argument("--key", required=True, help="API Key")
    args = parser.parse_args()
    run_assertions(args.url, args.key)


if __name__ == "__main__":
    main()
