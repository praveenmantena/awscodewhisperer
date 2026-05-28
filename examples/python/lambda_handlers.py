"""
lambda_handlers.py — AWS Lambda handler examples for common event sources.

Each handler is properly typed, documented, and follows the single responsibility principle.
CodeWhisperer generates better suggestions when you annotate parameter types and
describe the expected event schema in the docstring.

Supported event sources:
  - API Gateway (HTTP API v2 and REST API)
  - SQS (batch processing with partial failure reporting)
  - DynamoDB Streams (INSERT / MODIFY / REMOVE)
  - S3 Events (object created / deleted)
  - EventBridge Scheduled Events (cron jobs)
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import boto3

logger = logging.getLogger(__name__)
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# Clients initialized outside handler (reused on warm invocations)
dynamodb = boto3.resource("dynamodb")
sns = boto3.client("sns")
s3 = boto3.client("s3")


# ─────────────────────────────────────────────────────────────────────────────
# Handler 1: API Gateway Proxy (HTTP API v2)
# ─────────────────────────────────────────────────────────────────────────────

def api_gateway_handler(event: dict, context: Any) -> dict:
    """
    Handle HTTP requests from API Gateway HTTP API v2.

    Expected event fields:
        event['requestContext']['http']['method'] — HTTP method
        event['pathParameters']                   — Path params (may be None)
        event['queryStringParameters']            — Query params (may be None)
        event['body']                             — Request body as string (may be None)
        event['headers']                          — Request headers

    Returns:
        API Gateway proxy response:
        {
            "statusCode": int,
            "headers": {"Content-Type": "application/json"},
            "body": "JSON string"
        }
    """
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path_params = event.get("pathParameters") or {}
    query_params = event.get("queryStringParameters") or {}

    logger.info(json.dumps({
        "requestId": context.aws_request_id,
        "method": method,
        "path": event.get("rawPath", "/"),
    }))

    try:
        if method == "GET" and path_params.get("id"):
            table = dynamodb.Table(os.environ["TABLE_NAME"])
            result = table.get_item(Key={"pk": path_params["id"]})
            if "Item" not in result:
                return _http_response(404, {"error": "Not found"})
            return _http_response(200, result["Item"])

        if method == "POST":
            body = json.loads(event.get("body") or "{}")
            # process body...
            return _http_response(201, {"message": "Created", "data": body})

        return _http_response(405, {"error": f"Method {method} not allowed"})

    except Exception as exc:
        logger.error("Unhandled exception: %s", exc, exc_info=True)
        return _http_response(500, {"error": "Internal server error"})


def _http_response(status_code: int, body: Any) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Content-Type-Options": "nosniff",
        },
        "body": json.dumps(body, default=str),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Handler 2: SQS Batch Processor with partial failure support
# ─────────────────────────────────────────────────────────────────────────────

def sqs_handler(event: dict, context: Any) -> dict:
    """
    Process a batch of SQS messages.

    Configure the event source mapping with:
        FunctionResponseTypes: [ReportBatchItemFailures]

    This returns only failed message IDs so the queue retries them while
    successfully processed messages are deleted automatically.

    Returns:
        {"batchItemFailures": [{"itemIdentifier": messageId}, ...]}
    """
    failed: list[dict] = []

    for record in event.get("Records", []):
        message_id = record["messageId"]
        try:
            body = json.loads(record["body"])
            logger.info(json.dumps({"messageId": message_id, "eventType": body.get("eventType")}))
            _process_message(body)

        except json.JSONDecodeError:
            # Poison pill — non-retryable; let it exhaust maxReceiveCount → DLQ
            logger.error("Non-JSON message %s — skipping (will go to DLQ after maxReceiveCount)", message_id)

        except RetryableProcessingError as exc:
            logger.warning("Retryable error for %s: %s", message_id, exc)
            failed.append({"itemIdentifier": message_id})

        except Exception as exc:
            logger.error("Unexpected error for %s: %s", message_id, exc, exc_info=True)
            failed.append({"itemIdentifier": message_id})

    return {"batchItemFailures": failed}


def _process_message(body: dict) -> None:
    """Handle a single SQS message payload."""
    event_type = body.get("eventType", "unknown")
    if event_type == "order.placed":
        order_id = body.get("orderId")
        logger.info("Processing order: %s", order_id)
        # business logic here
    else:
        logger.info("Unknown eventType %r — skipping", event_type)


class RetryableProcessingError(Exception):
    """Raised for transient errors that should be retried."""


# ─────────────────────────────────────────────────────────────────────────────
# Handler 3: DynamoDB Streams — react to table changes
# ─────────────────────────────────────────────────────────────────────────────

def dynamodb_streams_handler(event: dict, context: Any) -> None:
    """
    React to DynamoDB table changes from a Streams trigger.

    Each record has:
        record['eventName']          — 'INSERT' | 'MODIFY' | 'REMOVE'
        record['dynamodb']['NewImage'] — new item (INSERT, MODIFY)
        record['dynamodb']['OldImage'] — previous item (MODIFY, REMOVE)

    Common use cases:
        - Sync changes to Elasticsearch
        - Publish change events to SNS/EventBridge
        - Maintain aggregate counters
        - Audit logging
    """
    from boto3.dynamodb.types import TypeDeserializer
    deserializer = TypeDeserializer()

    def deserialize(image: dict) -> dict:
        return {k: deserializer.deserialize(v) for k, v in image.items()}

    for record in event.get("Records", []):
        event_name = record["eventName"]
        db = record.get("dynamodb", {})

        new_item = deserialize(db.get("NewImage", {}))
        old_item = deserialize(db.get("OldImage", {}))

        logger.info(json.dumps({
            "streamEvent": event_name,
            "pk": new_item.get("pk") or old_item.get("pk"),
        }))

        if event_name == "INSERT":
            _on_item_created(new_item)
        elif event_name == "MODIFY":
            _on_item_updated(old_item, new_item)
        elif event_name == "REMOVE":
            _on_item_deleted(old_item)


def _on_item_created(item: dict) -> None:
    topic_arn = os.environ.get("EVENTS_TOPIC_ARN")
    if topic_arn:
        sns.publish(
            TopicArn=topic_arn,
            Message=json.dumps({"eventType": "item.created", "item": item}, default=str),
        )


def _on_item_updated(old: dict, new: dict) -> None:
    changed = [k for k in new if new.get(k) != old.get(k)]
    logger.info("Updated fields: %s", changed)


def _on_item_deleted(item: dict) -> None:
    logger.info("Item deleted: pk=%s", item.get("pk"))


# ─────────────────────────────────────────────────────────────────────────────
# Handler 4: S3 Event — process objects when they are uploaded
# ─────────────────────────────────────────────────────────────────────────────

def s3_event_handler(event: dict, context: Any) -> None:
    """
    Handle S3 event notifications (object created / removed).

    Triggered by: S3 bucket notification → Lambda
    Event source: s3:ObjectCreated:*, s3:ObjectRemoved:*

    Each record contains:
        record['s3']['bucket']['name']      — bucket name
        record['s3']['object']['key']       — URL-encoded object key
        record['s3']['object']['size']      — object size in bytes
        record['eventName']                 — e.g. 'ObjectCreated:Put'

    Example use case: Generate a thumbnail when an image is uploaded.
    """
    from urllib.parse import unquote_plus

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        size = record["s3"]["object"].get("size", 0)
        event_name = record.get("eventName", "")

        logger.info(json.dumps({
            "bucket": bucket,
            "key": key,
            "size": size,
            "eventName": event_name,
        }))

        if event_name.startswith("ObjectCreated"):
            _process_new_object(bucket, key, size)
        elif event_name.startswith("ObjectRemoved"):
            _handle_deleted_object(bucket, key)


def _process_new_object(bucket: str, key: str, size: int) -> None:
    """Process a newly uploaded S3 object."""
    if key.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
        logger.info("Image uploaded — triggering thumbnail generation: %s/%s", bucket, key)
        # In production: invoke a media processing Step Function or queue a job
    else:
        logger.info("Non-image file uploaded: %s/%s (%d bytes)", bucket, key, size)


def _handle_deleted_object(bucket: str, key: str) -> None:
    """Handle S3 object deletion (e.g. remove from cache/index)."""
    logger.info("Object deleted: %s/%s", bucket, key)


# ─────────────────────────────────────────────────────────────────────────────
# Handler 5: EventBridge Scheduled Event (cron job)
# ─────────────────────────────────────────────────────────────────────────────

def scheduled_event_handler(event: dict, context: Any) -> dict:
    """
    Handle a scheduled EventBridge rule invocation (cron or rate expression).

    Event fields:
        event['source']      — 'aws.events'
        event['detail-type'] — 'Scheduled Event'
        event['time']        — ISO-8601 timestamp of the scheduled fire time
        event['id']          — Unique event ID

    Example use cases:
        - Nightly data aggregation
        - Sending digest emails
        - Expiring stale records
        - Health checks

    Schedule expressions (in EventBridge rule):
        rate(5 minutes)        — every 5 minutes
        cron(0 6 * * ? *)      — every day at 06:00 UTC
        cron(0 8 ? * MON-FRI *) — weekdays at 08:00 UTC
    """
    scheduled_time = event.get("time", "unknown")
    rule_name = event.get("resources", ["unknown"])[0].split("/")[-1]

    logger.info(json.dumps({
        "rule": rule_name,
        "scheduledTime": scheduled_time,
        "lambdaRequestId": context.aws_request_id,
        "remainingTimeMs": context.get_remaining_time_in_millis(),
    }))

    results = _run_scheduled_job()

    logger.info(json.dumps({"jobResults": results}))
    return results


def _run_scheduled_job() -> dict:
    """
    Perform the scheduled work.

    Returns a summary dict for logging/monitoring.
    """
    table = dynamodb.Table(os.environ.get("TABLE_NAME", "my-table"))

    # Example: scan for expired items and delete them
    import time
    now = int(time.time())

    response = table.scan(
        FilterExpression="expires_at < :now",
        ExpressionAttributeValues={":now": now},
        Limit=100,  # process in small batches to stay within Lambda timeout
    )

    expired_items = response.get("Items", [])
    deleted_count = 0

    with table.batch_writer() as batch:
        for item in expired_items:
            batch.delete_item(Key={"pk": item["pk"]})
            deleted_count += 1

    return {
        "status": "completed",
        "deletedCount": deleted_count,
        "hasMoreItems": "LastEvaluatedKey" in response,
    }
