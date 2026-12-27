"""
Local unit tests for Students CRUD Lambda, Authorizer Lambda, and Stream Processor Lambda.
Mocks DynamoDB so tests run offline without AWS credentials or boto3 installed.
"""

import importlib.util
import json
import os
import sys
import types
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parent.parent


def _ensure_boto3_stubs():
    """Provide lightweight stubs if boto3/botocore are not installed locally."""
    if "boto3" not in sys.modules:
        boto3_mod = types.ModuleType("boto3")
        boto3_mod.resource = MagicMock()
        sys.modules["boto3"] = boto3_mod

        cond_mod = types.ModuleType("boto3.dynamodb.conditions")

        class _Key:
            def __init__(self, name):
                self.name = name

            def eq(self, val):
                return ("eq", self.name, val)

        cond_mod.Key = _Key
        cond_mod.Attr = _Key
        sys.modules["boto3.dynamodb"] = types.ModuleType("boto3.dynamodb")
        sys.modules["boto3.dynamodb.conditions"] = cond_mod

    if "botocore.exceptions" not in sys.modules:
        exc_mod = types.ModuleType("botocore.exceptions")

        class ClientError(Exception):
            def __init__(self, error_response, operation_name="MockOp"):
                super().__init__(error_response["Error"]["Code"])
                self.response = error_response
                self.operation_name = operation_name

        exc_mod.ClientError = ClientError
        sys.modules["botocore"] = types.ModuleType("botocore")
        sys.modules["botocore.exceptions"] = exc_mod


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ensure_boto3_stubs()
from botocore.exceptions import ClientError  # noqa: E402

students_api = _load_module("students_api", "backend/students_api/lambda_function.py")
stream_proc = _load_module("stream_proc", "backend/stream_processor/lambda_function.py")


class DummyContext:
    aws_request_id = "test-req-123"


class TestStudentsApi(unittest.TestCase):
    def setUp(self):
        self.mock_table = MagicMock()
        students_api.table = self.mock_table
        self.ctx = DummyContext()

    def test_cors_preflight(self):
        res = students_api.lambda_handler({"httpMethod": "OPTIONS"}, self.ctx)
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(res["headers"]["Access-Control-Allow-Origin"], "*")

    def test_create_student_success(self):
        event = {
            "httpMethod": "POST",
            "body": json.dumps({
                "studentId": "24110335",
                "fullName": "Nguyen Van A",
                "email": "24110335@student.hcmute.edu.vn",
                "major": "CNTT",
                "gpa": 3.5,
            }),
        }
        res = students_api.lambda_handler(event, self.ctx)
        self.assertEqual(res["statusCode"], 201)
        body = json.loads(res["body"])
        self.assertEqual(body["studentId"], "24110335")
        self.assertEqual(body["entityType"], "STUDENT")
        self.assertEqual(body["status"], "ACTIVE")
        self.mock_table.put_item.assert_called_once()

    def test_create_student_validation_error(self):
        event = {
            "httpMethod": "POST",
            "body": json.dumps({
                "studentId": "24110335",
                "fullName": "A",
                "email": "bad-email",
                "major": "CNTT",
                "gpa": 4.5,
            }),
        }
        res = students_api.lambda_handler(event, self.ctx)
        self.assertEqual(res["statusCode"], 400)
        body = json.loads(res["body"])
        self.assertEqual(body["error"], "Validation failed")
        self.mock_table.put_item.assert_not_called()

    def test_create_student_conflict(self):
        self.mock_table.put_item.side_effect = ClientError(
            {"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem"
        )
        event = {
            "httpMethod": "POST",
            "body": json.dumps({
                "studentId": "24110335",
                "fullName": "Nguyen Van A",
                "email": "24110335@student.hcmute.edu.vn",
                "major": "CNTT",
            }),
        }
        res = students_api.lambda_handler(event, self.ctx)
        self.assertEqual(res["statusCode"], 409)

    def test_list_students_uses_gsi_no_scan(self):
        self.mock_table.query.return_value = {"Items": [{"studentId": "24110335", "gpa": Decimal("3.5")}]}

        for params, expected_index in [
            (None, "EntityIndex"),
            ({"major": "CNTT"}, "MajorIndex"),
            ({"status": "active"}, "StatusIndex"),
            ({"major": "CNTT", "status": "inactive"}, "MajorIndex"),
        ]:
            res = students_api.lambda_handler(
                {"httpMethod": "GET", "queryStringParameters": params}, self.ctx
            )
            self.assertEqual(res["statusCode"], 200)
            body = json.loads(res["body"])
            self.assertEqual(body["queryIndex"], expected_index)

        # Combined major + status must pass FilterExpression to MajorIndex Query (Zero-Scan)
        last_call_kwargs = self.mock_table.query.call_args.kwargs
        self.assertEqual(last_call_kwargs["IndexName"], "MajorIndex")
        self.assertEqual(last_call_kwargs["FilterExpression"], ("eq", "status", "INACTIVE"))
        self.mock_table.scan.assert_not_called()

    def test_get_student_not_found(self):
        self.mock_table.get_item.return_value = {}
        res = students_api.lambda_handler(
            {"httpMethod": "GET", "pathParameters": {"studentId": "999999"}}, self.ctx
        )
        self.assertEqual(res["statusCode"], 404)

    def test_update_student_success(self):
        self.mock_table.update_item.return_value = {
            "Attributes": {"studentId": "24110335", "status": "GRADUATED", "gpa": Decimal("3.8")}
        }
        event = {
            "httpMethod": "PUT",
            "pathParameters": {"studentId": "24110335"},
            "body": json.dumps({"status": "GRADUATED", "gpa": 3.8}),
        }
        res = students_api.lambda_handler(event, self.ctx)
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(json.loads(res["body"])["status"], "GRADUATED")

    def test_delete_student_success(self):
        res = students_api.lambda_handler(
            {"httpMethod": "DELETE", "pathParameters": {"studentId": "24110335"}}, self.ctx
        )
        self.assertEqual(res["statusCode"], 200)
        self.mock_table.delete_item.assert_called_once()


class TestAuthorizerAndStream(unittest.TestCase):
    def test_authorizer_allow_and_deny(self):
        os.environ["VALID_API_KEYS"] = "secret-key-123"
        auth = _load_module("authorizer", "backend/authorizer/lambda_function.py")
        ctx = DummyContext()

        allow_res = auth.lambda_handler(
            {
                "headers": {"X-Api-Key": "secret-key-123"},
                "methodArn": "arn:aws:execute-api:us-east-1:123456:api123/prod/GET/students",
            },
            ctx,
        )
        self.assertEqual(allow_res["policyDocument"]["Statement"][0]["Effect"], "Allow")
        self.assertEqual(allow_res["usageIdentifierKey"], "secret-key-123")

        deny_res = auth.lambda_handler(
            {
                "headers": {"X-Api-Key": "wrong-key"},
                "methodArn": "arn:aws:execute-api:us-east-1:123456:api123/prod/GET/students",
            },
            ctx,
        )
        self.assertEqual(deny_res["policyDocument"]["Statement"][0]["Effect"], "Deny")
        self.assertNotIn("usageIdentifierKey", deny_res)

    def test_stream_processor(self):
        res = stream_proc.lambda_handler(
            {
                "Records": [
                    {
                        "eventName": "INSERT",
                        "eventID": "evt-1",
                        "dynamodb": {"Keys": {"studentId": {"S": "24110335"}}},
                    }
                ]
            },
            DummyContext(),
        )
        self.assertEqual(res["processed"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
