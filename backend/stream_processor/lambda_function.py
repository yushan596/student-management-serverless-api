"""
DynamoDB Streams Processor Lambda.
Triggered by `Students` table stream (NEW_AND_OLD_IMAGES) to log structured audit events.
"""

import json
from datetime import datetime, timezone


def lambda_handler(event, context):
    records = event.get("Records", [])
    for record in records:
        event_name = record.get("eventName")  # INSERT, MODIFY, REMOVE
        keys = record.get("dynamodb", {}).get("Keys", {})
        student_id = keys.get("studentId", {}).get("S", "unknown")

        audit_log = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": "INFO",
            "action": f"DDB_STREAM_{event_name}",
            "requestId": getattr(context, "aws_request_id", "local"),
            "studentId": student_id,
            "eventID": record.get("eventID"),
        }
        print(json.dumps(audit_log))

    return {"processed": len(records)}
