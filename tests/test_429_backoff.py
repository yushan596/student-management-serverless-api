"""
Test script for API Gateway Usage Plan throttling (429 Too Many Requests)
and exponential backoff + retry behavior.
Documents every 429 response into a JSON report for project evidence.

Usage:
  python tests/test_429_backoff.py --url https://xxxx.execute-api.us-east-1.amazonaws.com/prod --key YOUR_API_KEY
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


def call_with_backoff(url: str, api_key: str, req_num: int, max_retries: int = 4, events_429: list = None):
    delay = 0.5
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers={"x-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, attempt
        except urllib.error.HTTPError as err:
            if err.code == 429:
                body = err.read().decode("utf-8", errors="replace")
                record = {
                    "requestNumber": req_num,
                    "attempt": attempt + 1,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "status": 429,
                    "retryAfterHeader": err.headers.get("Retry-After"),
                    "requestIdHeader": err.headers.get("x-amzn-RequestId"),
                    "backoffSeconds": delay if attempt < max_retries else None,
                    "responseBody": body,
                }
                if events_429 is not None:
                    events_429.append(record)

                if attempt < max_retries:
                    print(f"[429] Req #{req_num} attempt {attempt + 1}. Retrying in {delay:.2f}s...")
                    time.sleep(delay)
                    delay *= 2
                else:
                    return 429, attempt
            else:
                return err.code, attempt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="API Gateway base URL")
    parser.add_argument("--key", required=True, help="API Key")
    parser.add_argument("--burst", type=int, default=20, help="Number of rapid requests to trigger 429")
    parser.add_argument("--report", default="tests/429_report.json", help="Output JSON path documenting 429 responses")
    args = parser.parse_args()

    endpoint = f"{args.url.rstrip('/')}/students"
    print(f"Sending {args.burst} rapid requests to {endpoint} with exponential backoff...")

    results = []
    events_429 = []
    for i in range(args.burst):
        status, retries = call_with_backoff(endpoint, args.key, i + 1, events_429=events_429)
        results.append({"requestNumber": i + 1, "finalStatus": status, "retries": retries})
        print(f"Req #{i + 1}: HTTP {status} (retries={retries})")

    report_data = {
        "endpoint": endpoint,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalRequests": len(results),
        "total429Events": len(events_429),
        "recovered200AfterRetry": sum(1 for r in results if r["finalStatus"] == 200 and r["retries"] > 0),
        "final429Failures": sum(1 for r in results if r["finalStatus"] == 429),
        "documented429Responses": events_429,
        "requestSummary": results,
    }
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    print(
        f"\nSummary: total={report_data['totalRequests']}, "
        f"429_events={report_data['total429Events']}, "
        f"recovered_200={report_data['recovered200AfterRetry']}, "
        f"final_429={report_data['final429Failures']}"
    )
    print(f"Detailed 429 report saved to: {args.report}")


if __name__ == "__main__":
    main()
