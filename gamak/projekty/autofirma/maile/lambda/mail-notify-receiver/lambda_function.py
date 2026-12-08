"""
Mail Notify Receiver — Faza 2 krok 6 (AWS-only część).

Endpoint API Gateway HTTP API: POST /email/notify
Format wejściowy: Pub/Sub push z Gmaila (https://cloud.google.com/pubsub/docs/push)

Pub/Sub push payload:
{
  "message": {
    "data": "<base64-encoded JSON {emailAddress, historyId}>",
    "messageId": "...",
    "publishTime": "...",
    "attributes": {...}
  },
  "subscription": "projects/.../subscriptions/..."
}

Co robi:
1. Parse API GW event → JSON body
2. Opcjonalnie weryfikuje Pub/Sub OIDC JWT (feature flag)
3. Decode Pub/Sub data (base64 → JSON {emailAddress, historyId})
4. SendMessage do SQS email-inbox-queue
5. Zwraca 200 (Pub/Sub retryuje na non-200)
"""

import os
import json
import base64
import logging
import boto3
from typing import Any

logger = logging.getLogger()
logger.setLevel(logging.INFO)

QUEUE_URL = os.environ["QUEUE_URL"]
JWT_VALIDATION_MODE = os.environ.get("JWT_VALIDATION_MODE", "off").lower()
JWT_EXPECTED_AUDIENCE = os.environ.get("JWT_EXPECTED_AUDIENCE", "")
JWT_EXPECTED_EMAIL = os.environ.get("JWT_EXPECTED_EMAIL", "")
sqs = boto3.client("sqs")


def _header(event: dict[str, Any], name: str) -> str:
    headers = event.get("headers") or {}
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value or ""
    return ""


def verify_pubsub_jwt(event: dict[str, Any]) -> tuple[bool, str]:
    """Verify Google Pub/Sub OIDC token without logging token value.

    Modes:
    - off: skip verification
    - warn: log failure but continue
    - required: reject missing/invalid token

    Deploy note: required/warn mode needs google-auth in the Lambda package.
    """
    if JWT_VALIDATION_MODE == "off":
        return True, "disabled"
    if not JWT_EXPECTED_AUDIENCE:
        return False, "missing expected audience"

    auth = _header(event, "authorization")
    if not auth.lower().startswith("bearer "):
        return False, "missing bearer token"
    token = auth.split(" ", 1)[1].strip()
    if not token:
        return False, "empty bearer token"

    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token
    except Exception as e:
        logger.error(f"google-auth import failed: {type(e).__name__}")
        return False, "google-auth unavailable"

    try:
        claims = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            JWT_EXPECTED_AUDIENCE,
        )
    except Exception as e:
        logger.warning(f"pubsub jwt verification failed: {type(e).__name__}")
        return False, "invalid token"

    issuer = claims.get("iss")
    if issuer not in ("accounts.google.com", "https://accounts.google.com"):
        return False, "invalid issuer"

    if JWT_EXPECTED_EMAIL:
        token_email = claims.get("email", "")
        email_verified = claims.get("email_verified")
        if token_email != JWT_EXPECTED_EMAIL or email_verified is not True:
            return False, "invalid service account"

    return True, "verified"


def lambda_handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "?")
    path = event.get("rawPath", "?")
    logger.info(f"Received {method} {path}")

    # Reject non-POST early
    if method != "POST":
        return {"statusCode": 405, "body": "method not allowed"}

    jwt_ok, jwt_reason = verify_pubsub_jwt(event)
    if not jwt_ok:
        if JWT_VALIDATION_MODE == "required":
            logger.warning(f"pubsub jwt rejected: {jwt_reason}")
            return {"statusCode": 401, "body": "unauthorized"}
        logger.warning(f"pubsub jwt warning: {jwt_reason}")

    body = event.get("body", "")
    if event.get("isBase64Encoded"):
        try:
            body = base64.b64decode(body).decode("utf-8")
        except Exception as e:
            logger.error(f"base64 decode failed: {e}")
            return {"statusCode": 400, "body": "invalid base64 body"}

    try:
        payload = json.loads(body) if body else {}
    except json.JSONDecodeError as e:
        logger.error(f"JSON parse failed: {e}")
        return {"statusCode": 400, "body": "invalid JSON"}

    pub_msg = payload.get("message")
    if not pub_msg or not isinstance(pub_msg, dict):
        logger.warning("missing 'message' in payload")
        return {"statusCode": 400, "body": "missing message"}

    # Pub/Sub data jest base64 encoded
    data_b64 = pub_msg.get("data", "")
    try:
        data_str = base64.b64decode(data_b64).decode("utf-8") if data_b64 else "{}"
        gmail_event = json.loads(data_str)
    except Exception as e:
        logger.error(f"Pub/Sub data decode failed: {e}")
        return {"statusCode": 400, "body": f"data decode error"}

    # Gmail watch zwraca {emailAddress, historyId}
    sqs_msg = {
        "gmail_event": gmail_event,
        "pub_msg_id": pub_msg.get("messageId"),
        "publish_time": pub_msg.get("publishTime"),
        "subscription": payload.get("subscription"),
        "request_id": context.aws_request_id,
    }

    try:
        resp = sqs.send_message(
            QueueUrl=QUEUE_URL,
            MessageBody=json.dumps(sqs_msg),
        )
        logger.info(f"SQS sent: {resp['MessageId']} for gmail_event=yes")
    except Exception as e:
        logger.exception("SQS send failed")
        # MUSI 5xx żeby Pub/Sub zrobił retry
        return {"statusCode": 500, "body": "sqs send failed"}

    # 200 = ack dla Pub/Sub, message zostanie usunięty z subscription queue
    return {
        "statusCode": 200,
        "body": json.dumps({"ok": True, "sqs_id": resp["MessageId"]}),
        "headers": {"Content-Type": "application/json"},
    }
