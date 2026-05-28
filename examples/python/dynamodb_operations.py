"""
dynamodb_operations.py — DynamoDB operations with CodeWhisperer-friendly patterns.

Covers: PutItem, GetItem, Query, Scan, UpdateItem, conditional writes,
        transactions, batch operations, and GSI queries.

DynamoDB access patterns:
  - Single-table design: all entities in one table, composite keys
  - pk (partition key) + sk (sort key) for hierarchical data
  - GSIs for alternative access patterns

Dependencies: boto3
Install: pip install boto3
"""

from __future__ import annotations

import os
import time
import uuid
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))
TABLE_NAME = os.environ.get("TABLE_NAME", "my-table")
table = dynamodb.Table(TABLE_NAME)


# ─────────────────────────────────────────────────────────────────────────────
# PutItem — write a new item or fully replace an existing one
# ─────────────────────────────────────────────────────────────────────────────

def put_item(pk: str, sk: str, attributes: dict) -> dict:
    """
    Write an item to DynamoDB (creates or fully replaces).

    Args:
        pk:         Partition key value (e.g. 'USER#user-123')
        sk:         Sort key value (e.g. 'PROFILE#user-123')
        attributes: Additional attributes to store

    Returns:
        The item as stored (pk + sk + attributes)

    Example:
        put_item(
            pk='USER#user-123',
            sk='PROFILE#user-123',
            attributes={'name': 'Alice', 'email': 'alice@example.com', 'age': 30}
        )
    """
    now = int(time.time())
    item = {
        "pk": pk,
        "sk": sk,
        "createdAt": now,
        "updatedAt": now,
        **{k: Decimal(str(v)) if isinstance(v, float) else v for k, v in attributes.items()},
    }
    table.put_item(Item=item)
    return item


# ─────────────────────────────────────────────────────────────────────────────
# GetItem — retrieve a single item by its primary key
# ─────────────────────────────────────────────────────────────────────────────

def get_item(pk: str, sk: str) -> dict | None:
    """
    Retrieve a single item by primary key (pk + sk).

    Returns None if the item does not exist.

    Args:
        pk: Partition key value
        sk: Sort key value

    Returns:
        Item dict or None

    Example:
        item = get_item('USER#user-123', 'PROFILE#user-123')
        if item:
            print(item['name'])
    """
    response = table.get_item(
        Key={"pk": pk, "sk": sk},
        ConsistentRead=True,  # use strongly consistent reads when freshness matters
    )
    return response.get("Item")


# ─────────────────────────────────────────────────────────────────────────────
# Query — retrieve multiple items by partition key, optionally filtering sort key
# ─────────────────────────────────────────────────────────────────────────────

def query_items(pk: str, sk_prefix: str | None = None, limit: int = 50) -> list[dict]:
    """
    Query all items in a partition, optionally filtering by sort key prefix.

    Handles pagination to return up to `limit` items.

    Args:
        pk:          Partition key value (e.g. 'USER#user-123')
        sk_prefix:   Sort key begins_with filter (e.g. 'ORDER#')
        limit:       Maximum number of items to return

    Returns:
        List of item dicts

    Example:
        # Get all orders for a user
        orders = query_items('USER#user-123', sk_prefix='ORDER#', limit=100)
    """
    key_condition = Key("pk").eq(pk)
    if sk_prefix:
        key_condition = key_condition & Key("sk").begins_with(sk_prefix)

    items: list[dict] = []
    kwargs: dict[str, Any] = {
        "KeyConditionExpression": key_condition,
        "Limit": min(limit, 1000),
        "ScanIndexForward": False,  # newest first (descending sort key order)
    }

    while len(items) < limit:
        response = table.query(**kwargs)
        items.extend(response.get("Items", []))

        if "LastEvaluatedKey" not in response or len(items) >= limit:
            break
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]

    return items[:limit]


# ─────────────────────────────────────────────────────────────────────────────
# Scan — retrieve all items matching a filter (use sparingly on large tables)
# ─────────────────────────────────────────────────────────────────────────────

def scan_with_filter(filter_field: str, filter_value: Any, limit: int = 100) -> list[dict]:
    """
    Scan the entire table for items matching a filter expression.

    WARNING: Scan reads every item in the table. Use only for:
      - Small tables (< 1 MB)
      - Admin/batch jobs (not request-path code)
      - When a GSI cannot be used

    Args:
        filter_field:  Attribute name to filter on
        filter_value:  Value to match
        limit:         Maximum items to return

    Returns:
        List of matching item dicts

    Example:
        inactive_users = scan_with_filter('status', 'inactive', limit=500)
    """
    items: list[dict] = []
    kwargs: dict[str, Any] = {
        "FilterExpression": Attr(filter_field).eq(filter_value),
        "Limit": 200,  # page size (not total limit)
    }

    while len(items) < limit:
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))

        if "LastEvaluatedKey" not in response or len(items) >= limit:
            break
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]

    return items[:limit]


# ─────────────────────────────────────────────────────────────────────────────
# UpdateItem — modify specific attributes without overwriting the whole item
# ─────────────────────────────────────────────────────────────────────────────

def update_item(pk: str, sk: str, updates: dict) -> dict:
    """
    Update specific attributes of an existing item.

    Uses UpdateExpression to modify only the specified fields.
    Automatically sets updatedAt timestamp.

    Args:
        pk:      Partition key value
        sk:      Sort key value
        updates: Dict of attribute names to new values

    Returns:
        Updated item attributes

    Raises:
        KeyError: If the item does not exist

    Example:
        updated = update_item(
            'USER#user-123',
            'PROFILE#user-123',
            {'email': 'newemail@example.com', 'lastLogin': int(time.time())}
        )
    """
    if not updates:
        raise ValueError("updates dict cannot be empty")

    set_parts = ["#updatedAt = :updatedAt"]
    expr_names = {"#updatedAt": "updatedAt"}
    expr_values: dict[str, Any] = {":updatedAt": int(time.time())}

    for i, (field, value) in enumerate(updates.items()):
        name_placeholder = f"#f{i}"
        value_placeholder = f":v{i}"
        set_parts.append(f"{name_placeholder} = {value_placeholder}")
        expr_names[name_placeholder] = field
        expr_values[value_placeholder] = Decimal(str(value)) if isinstance(value, float) else value

    response = table.update_item(
        Key={"pk": pk, "sk": sk},
        UpdateExpression="SET " + ", ".join(set_parts),
        ExpressionAttributeNames=expr_names,
        ExpressionAttributeValues=expr_values,
        ConditionExpression="attribute_exists(pk)",  # fail if item doesn't exist
        ReturnValues="ALL_NEW",
    )
    return response["Attributes"]


# ─────────────────────────────────────────────────────────────────────────────
# Conditional write — PutItem only if the item does not already exist
# ─────────────────────────────────────────────────────────────────────────────

def create_if_not_exists(pk: str, sk: str, attributes: dict) -> bool:
    """
    Create an item only if it does not already exist (idempotent create).

    Uses a condition expression to prevent overwriting existing items.

    Args:
        pk:         Partition key value
        sk:         Sort key value
        attributes: Item attributes

    Returns:
        True if created, False if item already exists

    Example:
        created = create_if_not_exists(
            'USER#user-123',
            'PROFILE#user-123',
            {'name': 'Alice', 'email': 'alice@example.com'}
        )
    """
    try:
        now = int(time.time())
        table.put_item(
            Item={"pk": pk, "sk": sk, "createdAt": now, "updatedAt": now, **attributes},
            ConditionExpression="attribute_not_exists(pk)",
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False  # item already exists
        raise


# ─────────────────────────────────────────────────────────────────────────────
# Transactions — all-or-nothing writes across multiple items
# ─────────────────────────────────────────────────────────────────────────────

def transfer_credits(from_pk: str, to_pk: str, amount: int) -> None:
    """
    Atomically transfer credits from one account to another using a transaction.

    Uses TransactWriteItems to ensure both operations succeed or both fail.
    Checks that the source account has enough credits (conditional expression).

    Args:
        from_pk:  PK of the source account (e.g. 'ACCOUNT#acc-001')
        to_pk:    PK of the destination account (e.g. 'ACCOUNT#acc-002')
        amount:   Number of credits to transfer (must be positive)

    Raises:
        ValueError:    If amount is not positive
        ClientError:   If the transaction fails (e.g. insufficient credits)

    Example:
        transfer_credits('ACCOUNT#acc-001', 'ACCOUNT#acc-002', 100)
    """
    if amount <= 0:
        raise ValueError("Transfer amount must be positive")

    dynamodb_client = boto3.client("dynamodb")

    try:
        dynamodb_client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": TABLE_NAME,
                        "Key": {"pk": {"S": from_pk}, "sk": {"S": "BALANCE"}},
                        "UpdateExpression": "SET credits = credits - :amount",
                        "ConditionExpression": "credits >= :amount",
                        "ExpressionAttributeValues": {":amount": {"N": str(amount)}},
                    }
                },
                {
                    "Update": {
                        "TableName": TABLE_NAME,
                        "Key": {"pk": {"S": to_pk}, "sk": {"S": "BALANCE"}},
                        "UpdateExpression": "SET credits = credits + :amount",
                        "ExpressionAttributeValues": {":amount": {"N": str(amount)}},
                    }
                },
            ]
        )
    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]
        if error_code == "TransactionCanceledException":
            raise ValueError(f"Transaction cancelled — insufficient credits or item not found") from exc
        raise


# ─────────────────────────────────────────────────────────────────────────────
# Batch write — write up to 25 items in a single request
# ─────────────────────────────────────────────────────────────────────────────

def batch_write_items(items: list[dict]) -> int:
    """
    Write a list of items to DynamoDB using batch_writer.

    Automatically handles chunking (max 25 per batch) and retries
    unprocessed items. Each item must include 'pk' and 'sk'.

    Args:
        items: List of item dicts, each with 'pk' and 'sk'

    Returns:
        Number of items successfully written

    Example:
        users = [{'pk': f'USER#{i}', 'sk': 'PROFILE', 'name': f'User {i}'} for i in range(100)]
        count = batch_write_items(users)
    """
    written = 0
    with table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=item)
            written += 1
    return written


# ─────────────────────────────────────────────────────────────────────────────
# GSI Query — query a Global Secondary Index for an alternative access pattern
# ─────────────────────────────────────────────────────────────────────────────

def query_by_email(email: str, gsi_name: str = "email-index") -> list[dict]:
    """
    Query a GSI to find items by email address.

    Assumes a GSI named 'email-index' with:
        Partition key: email (String)
        Sort key: (none, or createdAt)

    Args:
        email:    Email address to look up
        gsi_name: Name of the GSI (default: 'email-index')

    Returns:
        List of items with the given email

    Example:
        users = query_by_email('alice@example.com')
    """
    response = table.query(
        IndexName=gsi_name,
        KeyConditionExpression=Key("email").eq(email),
    )
    return response.get("Items", [])
