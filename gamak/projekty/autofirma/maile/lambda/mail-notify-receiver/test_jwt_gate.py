import base64
import importlib.util
import json
import os
from pathlib import Path


os.environ.setdefault("QUEUE_URL", "https://sqs.eu-central-1.amazonaws.com/123/test")
os.environ.setdefault("AWS_DEFAULT_REGION", "eu-central-1")
os.environ.setdefault("JWT_EXPECTED_AUDIENCE", "https://example.test/email/notify")

module_path = Path(__file__).with_name("lambda_function.py")
spec = importlib.util.spec_from_file_location("receiver", module_path)
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)


class FakeContext:
    aws_request_id = "local-test-request"


class FakeSqs:
    def __init__(self):
        self.messages = []

    def send_message(self, **kwargs):
        self.messages.append(kwargs)
        return {"MessageId": "local-sqs-message"}


def make_event(auth_header=None):
    gmail_event = {"emailAddress": "test@example.com", "historyId": "123"}
    body = {
        "message": {
            "data": base64.b64encode(json.dumps(gmail_event).encode("utf-8")).decode("ascii"),
            "messageId": "pubsub-message",
            "publishTime": "2026-05-19T12:00:00Z",
        },
        "subscription": "projects/test/subscriptions/gmail-watch-push",
    }
    headers = {}
    if auth_header is not None:
        headers["authorization"] = auth_header
    return {
        "requestContext": {"http": {"method": "POST"}},
        "rawPath": "/email/notify",
        "headers": headers,
        "body": json.dumps(body),
        "isBase64Encoded": False,
    }


def run_case(name, mode, verifier, event, expected_status):
    receiver.JWT_VALIDATION_MODE = mode
    receiver.sqs = FakeSqs()
    receiver.verify_pubsub_jwt = verifier
    response = receiver.lambda_handler(event, FakeContext())
    actual = response["statusCode"]
    assert actual == expected_status, f"{name}: expected {expected_status}, got {actual}"
    print(f"PASS {name}: {actual}")


def main():
    run_case(
        "off_allows_without_authorization",
        "off",
        lambda event: (True, "disabled"),
        make_event(),
        200,
    )
    run_case(
        "required_rejects_missing_authorization",
        "required",
        lambda event: (False, "missing bearer token"),
        make_event(),
        401,
    )
    run_case(
        "required_allows_valid_bearer",
        "required",
        lambda event: (True, "verified"),
        make_event("Bearer mock.valid.jwt"),
        200,
    )
    run_case(
        "warn_allows_invalid_but_logs",
        "warn",
        lambda event: (False, "invalid token"),
        make_event("Bearer mock.invalid.jwt"),
        200,
    )


if __name__ == "__main__":
    main()
