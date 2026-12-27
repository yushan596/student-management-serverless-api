"""
AWS Lambda handler for Student Management CRUD REST API.
Runtime: Python 3.12 (uses built-in boto3, zero external dependencies).
Access patterns: 100% GetItem / PutItem / UpdateItem / DeleteItem / Query (NO Scan).
"""

import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

TABLE_NAME = os.environ.get("TABLE_NAME", "Students")
ALLOWED_STATUSES = {"ACTIVE", "INACTIVE", "GRADUATED"}
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


class DecimalEncoder(json.JSONEncoder):
    """Serialize DynamoDB Decimal values cleanly to int or float."""

    def default(self, obj):
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def log_json(level: str, action: str, request_id: str, **details):
    """Emit structured JSON logs for CloudWatch Logs Insights."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "action": action,
        "requestId": request_id,
        **details,
    }
    print(json.dumps(entry, cls=DecimalEncoder))


def build_response(status_code: int, body: dict):
    """Build API Gateway proxy response with CORS headers."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,x-api-key,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
        },
        "body": json.dumps(body, cls=DecimalEncoder),
    }


def parse_body(event: dict):
    """Parse JSON request body safely."""
    raw = event.get("body")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def validate_student_payload(data: dict, is_update: bool = False):
    """Validate student fields; return list of error messages."""
    errors = []
    required = [] if is_update else ["studentId", "fullName", "email", "major"]
    for field in required:
        if not str(data.get(field, "")).strip():
            errors.append(f"'{field}' is required.")

    if "email" in data and data["email"] is not None:
        if not EMAIL_REGEX.match(str(data["email"]).strip()):
            errors.append("'email' format is invalid.")

    if "status" in data and data["status"] is not None:
        if str(data["status"]).upper() not in ALLOWED_STATUSES:
            errors.append(f"'status' must be one of {sorted(ALLOWED_STATUSES)}.")

    if "gpa" in data and data["gpa"] is not None:
        try:
            gpa = float(data["gpa"])
            if not (0.0 <= gpa <= 4.0):
                errors.append("'gpa' must be between 0.0 and 4.0.")
        except (TypeError, ValueError):
            errors.append("'gpa' must be a number.")

    return errors


def list_students(query_params: dict, request_id: str):
    """Query students via GSI without ever performing a full table Scan."""
    major = (query_params or {}).get("major")
    status = (query_params or {}).get("status")

    if major:
        query_kwargs = {
            "IndexName": "MajorIndex",
            "KeyConditionExpression": Key("major").eq(major.strip()),
        }
        if status:
            query_kwargs["FilterExpression"] = Attr("status").eq(status.strip().upper())
        res = table.query(**query_kwargs)
        index_used = "MajorIndex"
    elif status:
        res = table.query(
            IndexName="StatusIndex",
            KeyConditionExpression=Key("status").eq(status.strip().upper()),
        )
        index_used = "StatusIndex"
    else:
        res = table.query(
            IndexName="EntityIndex",
            KeyConditionExpression=Key("entityType").eq("STUDENT"),
        )
        index_used = "EntityIndex"

    items = res.get("Items", [])
    log_json("INFO", "LIST_STUDENTS", request_id, indexUsed=index_used, count=len(items))
    return build_response(200, {"items": items, "count": len(items), "queryIndex": index_used})


def get_student(student_id: str, request_id: str):
    res = table.get_item(Key={"studentId": student_id})
    item = res.get("Item")
    if not item:
        log_json("WARN", "GET_STUDENT_NOT_FOUND", request_id, studentId=student_id)
        return build_response(404, {"error": f"Student '{student_id}' not found."})

    log_json("INFO", "GET_STUDENT", request_id, studentId=student_id)
    return build_response(200, item)


def create_student(data: dict, request_id: str):
    if not isinstance(data, dict):
        return build_response(400, {"error": "Invalid JSON body."})

    errors = validate_student_payload(data, is_update=False)
    if errors:
        return build_response(400, {"error": "Validation failed", "details": errors})

    now = datetime.now(timezone.utc).isoformat()
    item = {
        "studentId": str(data["studentId"]).strip(),
        "fullName": str(data["fullName"]).strip(),
        "email": str(data["email"]).strip(),
        "major": str(data["major"]).strip(),
        "status": str(data.get("status", "ACTIVE")).strip().upper(),
        "entityType": "STUDENT",
        "createdAt": now,
        "updatedAt": now,
    }
    if data.get("gpa") is not None:
        item["gpa"] = Decimal(str(data["gpa"]))

    try:
        table.put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(studentId)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            log_json("WARN", "CREATE_STUDENT_CONFLICT", request_id, studentId=item["studentId"])
            return build_response(409, {"error": f"Student '{item['studentId']}' already exists."})
        raise

    log_json("INFO", "CREATE_STUDENT", request_id, studentId=item["studentId"])
    return build_response(201, item)


def update_student(student_id: str, data: dict, request_id: str):
    if not isinstance(data, dict) or not data:
        return build_response(400, {"error": "Invalid or empty JSON body."})

    errors = validate_student_payload(data, is_update=True)
    if errors:
        return build_response(400, {"error": "Validation failed", "details": errors})

    updatable = {}
    for key in ("fullName", "email", "major"):
        if key in data and data[key] is not None:
            updatable[key] = str(data[key]).strip()
    if "status" in data and data["status"] is not None:
        updatable["status"] = str(data["status"]).strip().upper()
    if "gpa" in data and data["gpa"] is not None:
        updatable["gpa"] = Decimal(str(data["gpa"]))

    if not updatable:
        return build_response(400, {"error": "No valid updatable fields provided."})

    updatable["updatedAt"] = datetime.now(timezone.utc).isoformat()

    expr_names = {}
    expr_values = {}
    set_clauses = []
    for idx, (k, v) in enumerate(updatable.items()):
        name_ph = f"#f{idx}"
        val_ph = f":v{idx}"
        expr_names[name_ph] = k
        expr_values[val_ph] = v
        set_clauses.append(f"{name_ph} = {val_ph}")

    try:
        res = table.update_item(
            Key={"studentId": student_id},
            UpdateExpression="SET " + ", ".join(set_clauses),
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values,
            ConditionExpression="attribute_exists(studentId)",
            ReturnValues="ALL_NEW",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            log_json("WARN", "UPDATE_STUDENT_NOT_FOUND", request_id, studentId=student_id)
            return build_response(404, {"error": f"Student '{student_id}' not found."})
        raise

    log_json("INFO", "UPDATE_STUDENT", request_id, studentId=student_id)
    return build_response(200, res["Attributes"])


def delete_student(student_id: str, request_id: str):
    try:
        table.delete_item(
            Key={"studentId": student_id},
            ConditionExpression="attribute_exists(studentId)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            log_json("WARN", "DELETE_STUDENT_NOT_FOUND", request_id, studentId=student_id)
            return build_response(404, {"error": f"Student '{student_id}' not found."})
        raise

    log_json("INFO", "DELETE_STUDENT", request_id, studentId=student_id)
    return build_response(200, {"message": "Student deleted", "studentId": student_id})


def lambda_handler(event, context):
    request_id = getattr(context, "aws_request_id", "local")
    method = event.get("httpMethod", "")
    path_params = event.get("pathParameters") or {}
    student_id = path_params.get("studentId")

    if method == "OPTIONS":
        return build_response(200, {"message": "CORS preflight OK"})

    try:
        if method == "GET" and not student_id:
            return list_students(event.get("queryStringParameters"), request_id)
        if method == "GET" and student_id:
            return get_student(student_id, request_id)
        if method == "POST" and not student_id:
            return create_student(parse_body(event), request_id)
        if method == "PUT" and student_id:
            return update_student(student_id, parse_body(event), request_id)
        if method == "DELETE" and student_id:
            return delete_student(student_id, request_id)

        return build_response(405, {"error": f"Method {method} not allowed on this resource."})
    except Exception as exc:
        log_json("ERROR", "UNHANDLED_EXCEPTION", request_id, error=str(exc))
        return build_response(500, {"error": "Internal server error"})
