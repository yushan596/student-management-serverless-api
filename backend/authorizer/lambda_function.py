"""
Lambda Authorizer (TOKEN / REQUEST) for API Key validation & per-user throttling.
Configure in API Gateway -> Authorizers -> Lambda Authorizer.
Returns `usageIdentifierKey` so API Gateway applies Usage Plan throttling per key.
"""

import json
import os
from datetime import datetime, timezone

# Comma-separated valid keys stored in Lambda environment variable (or validate via DynamoDB)
VALID_API_KEYS = {
    k.strip() for k in os.environ.get("VALID_API_KEYS", "").split(",") if k.strip()
}


def generate_policy(principal_id: str, effect: str, resource: str, api_key: str = None):
    policy = {
        "principalId": principal_id,
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Action": "execute-api:Invoke",
                    "Effect": effect,
                    "Resource": resource,
                }
            ],
        },
    }
    if api_key and effect == "Allow":
        policy["usageIdentifierKey"] = api_key
    return policy


def lambda_handler(event, context):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    api_key = headers.get("x-api-key") or event.get("authorizationToken", "")
    method_arn = event.get("methodArn", "*")

    # Allow wildcard across stage methods so cached policy works for GET/POST/PUT/DELETE
    arn_parts = method_arn.split(":")
    base_arn = ":".join(arn_parts[:5]) + ":" + arn_parts[5].split("/")[0] + "/*/*" if len(arn_parts) >= 6 else "*"

    is_valid = bool(api_key) and (not VALID_API_KEYS or api_key in VALID_API_KEYS)

    print(json.dumps({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "INFO" if is_valid else "WARN",
        "action": "AUTHORIZER_CHECK",
        "requestId": getattr(context, "aws_request_id", "local"),
        "allowed": is_valid,
    }))

    if is_valid:
        return generate_policy(f"user-{api_key[:6]}", "Allow", base_arn, api_key=api_key)
    return generate_policy("anonymous", "Deny", base_arn)
