"""
Test script for API Gateway Usage Plan throttling (429 Too Many Requests)
and exponential backoff + jitter retry behavior.
Documents every 429 response into a JSON report for project evidence.

Usage:
  python tests/test_429_backoff.py --url https://xxxx.execute-api.us-east-1.amazonaws.com/prod --key YOUR_API_KEY
"""

import argparse
import concurrent.futures
import json
import random
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

LOCK = threading.Lock()


def call_with_backoff(url: str, api_key: str, req_num: int, max_retries: int = 5, events_429: list = None):
    delay = 0.5
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers={"x-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, attempt
        except urllib.error.HTTPError as err:
            if err.code == 429:
                body = err.read().decode("utf-8", errors="replace")
                sleep_time = round(delay + random.uniform(0.05, 0.25), 3) if attempt < max_retries else None
                record = {
                    "requestNumber": req_num,
                    "attempt": attempt + 1,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "status": 429,
                    "retryAfterHeader": err.headers.get("Retry-After"),
                    "requestIdHeader": err.headers.get("x-amzn-RequestId"),
                    "backoffSeconds": sleep_time,
                    "responseBody": body,
                }
                if events_429 is not None:
                    with LOCK:
                        events_429.append(record)

                if attempt < max_retries:
                    print(f"[429] Req #{req_num:02d} attempt {attempt + 1} -> backoff {sleep_time:.2f}s")
                    time.sleep(sleep_time)
                    delay *= 2
                else:
                    return 429, attempt
            else:
                return err.code, attempt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="API Gateway base URL")
    parser.add_argument("--key", required=True, help="API Key")
    parser.add_argument("--burst", type=int, default=30, help="Total rapid requests to send")
    parser.add_argument("--concurrency", type=int, default=15, help="Concurrent worker threads to exceed Burst=10")
    parser.add_argument("--report", default="tests/429_report.json", help="Output JSON path documenting 429 responses")
    args = parser.parse_args()

    endpoint = f"{args.url.rstrip('/')}/students"
    print(f"Sending {args.burst} requests (concurrency={args.concurrency}) to {endpoint} with exponential backoff...")

    events_429 = []
    results = []

    def worker(i):
        status, retries = call_with_backoff(endpoint, args.key, i, events_429=events_429)
        print(f"Req #{i:02d}: Final HTTP {status} (retries={retries})")
        return {"requestNumber": i, "finalStatus": status, "retries": retries}

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [executor.submit(worker, i + 1) for i in range(args.burst)]
        for fut in concurrent.futures.as_completed(futures):
            results.append(fut.result())

    results.sort(key=lambda r: r["requestNumber"])
    events_429.sort(key=lambda e: (e["timestamp"], e["requestNumber"]))

    report_data = {
        "endpoint": endpoint,
        "usagePlanConfig": {"ratePerSecond": 5, "burstLimit": 10, "quotaPerDay": 1000},
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalRequests": len(results),
        "concurrency": args.concurrency,
        "total429Events": len(events_429),
        "recovered200AfterRetry": sum(1 for r in results if r["finalStatus"] == 200 and r["retries"] > 0),
        "totalFinal200": sum(1 for r in results if r["finalStatus"] == 200),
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
        f"total_200={report_data['totalFinal200']}, "
        f"final_429={report_data['final429Failures']}"
    )
    print(f"Detailed 429 report saved to: {args.report}")


if __name__ == "__main__":
    main()
