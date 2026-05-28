"""
s3_operations.py — AWS S3 operations with CodeWhisperer-friendly patterns.

Each function is documented with a clear intent comment at the top.
CodeWhisperer generates better completions when you write:
  1. A docstring or comment describing WHAT the function does
  2. The function signature with type hints
  3. Example inputs/outputs in the docstring

Dependencies: boto3, botocore
Install: pip install boto3
"""

from __future__ import annotations

import io
import os
from typing import Iterator

import boto3
from botocore.exceptions import ClientError
from botocore.config import Config

# Initialize S3 client once (reuse across calls)
# Using path-style addressing and explicit region for compatibility
s3_client = boto3.client(
    "s3",
    region_name=os.environ.get("AWS_REGION", "us-east-1"),
    config=Config(
        retries={"max_attempts": 3, "mode": "adaptive"},
        signature_version="s3v4",
    ),
)
s3_resource = boto3.resource("s3")


# ─────────────────────────────────────────────────────────────────────────────
# Upload a file to S3 from a local path
# ─────────────────────────────────────────────────────────────────────────────

def upload_file(local_path: str, bucket: str, key: str, content_type: str = "application/octet-stream") -> str:
    """
    Upload a local file to S3 and return its S3 URI.

    Args:
        local_path:   Absolute path to the local file (e.g. '/tmp/report.pdf')
        bucket:       S3 bucket name
        key:          S3 object key (e.g. 'reports/2026/report.pdf')
        content_type: MIME type (default: application/octet-stream)

    Returns:
        S3 URI string: 's3://{bucket}/{key}'

    Raises:
        FileNotFoundError: If local_path does not exist
        ClientError: If the upload fails (permissions, bucket not found, etc.)

    Example:
        uri = upload_file('/tmp/invoice.pdf', 'my-bucket', 'invoices/inv-001.pdf', 'application/pdf')
        # → 's3://my-bucket/invoices/inv-001.pdf'
    """
    if not os.path.exists(local_path):
        raise FileNotFoundError(f"File not found: {local_path}")

    s3_client.upload_file(
        Filename=local_path,
        Bucket=bucket,
        Key=key,
        ExtraArgs={"ContentType": content_type},
    )
    return f"s3://{bucket}/{key}"


# ─────────────────────────────────────────────────────────────────────────────
# Download a file from S3 to a local path
# ─────────────────────────────────────────────────────────────────────────────

def download_file(bucket: str, key: str, local_path: str) -> None:
    """
    Download an S3 object to a local file path.

    Creates parent directories if they do not exist.

    Args:
        bucket:     S3 bucket name
        key:        S3 object key
        local_path: Destination local path (e.g. '/tmp/downloads/report.pdf')

    Raises:
        ClientError: 404 if the object does not exist; 403 if access is denied

    Example:
        download_file('my-bucket', 'reports/report.pdf', '/tmp/report.pdf')
    """
    os.makedirs(os.path.dirname(local_path) or ".", exist_ok=True)

    try:
        s3_client.download_file(Bucket=bucket, Key=key, Filename=local_path)
    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]
        if error_code in ("404", "NoSuchKey"):
            raise FileNotFoundError(f"Object not found: s3://{bucket}/{key}") from exc
        raise


# ─────────────────────────────────────────────────────────────────────────────
# List all objects in an S3 bucket prefix (handles pagination automatically)
# ─────────────────────────────────────────────────────────────────────────────

def list_objects(bucket: str, prefix: str = "", max_keys: int = 1000) -> list[dict]:
    """
    List all S3 objects under a prefix, handling pagination.

    Args:
        bucket:   S3 bucket name
        prefix:   Key prefix to filter (e.g. 'reports/2026/')
        max_keys: Maximum number of keys to return total

    Returns:
        List of dicts with keys: Key, Size, LastModified, ETag, StorageClass

    Example:
        objects = list_objects('my-bucket', prefix='reports/2026/')
        for obj in objects:
            print(obj['Key'], obj['Size'])
    """
    paginator = s3_client.get_paginator("list_objects_v2")
    pages = paginator.paginate(
        Bucket=bucket,
        Prefix=prefix,
        PaginationConfig={"MaxItems": max_keys, "PageSize": min(max_keys, 1000)},
    )

    results = []
    for page in pages:
        for obj in page.get("Contents", []):
            results.append({
                "Key": obj["Key"],
                "Size": obj["Size"],
                "LastModified": obj["LastModified"].isoformat(),
                "ETag": obj["ETag"].strip('"'),
                "StorageClass": obj.get("StorageClass", "STANDARD"),
            })
    return results


# ─────────────────────────────────────────────────────────────────────────────
# Generate a presigned URL for temporary S3 object access (GET or PUT)
# ─────────────────────────────────────────────────────────────────────────────

def generate_presigned_url(
    bucket: str,
    key: str,
    operation: str = "get_object",
    expiry_seconds: int = 3600,
) -> str:
    """
    Generate a presigned URL that grants temporary access to an S3 object.

    Args:
        bucket:          S3 bucket name
        key:             S3 object key
        operation:       'get_object' for downloads, 'put_object' for uploads
        expiry_seconds:  URL validity in seconds (default: 1 hour, max: 7 days)

    Returns:
        HTTPS presigned URL string

    Example:
        # Allow a client to download without AWS credentials
        url = generate_presigned_url('my-bucket', 'reports/report.pdf', expiry_seconds=300)

        # Allow a client to upload directly to S3
        upload_url = generate_presigned_url('my-bucket', 'uploads/photo.jpg', 'put_object')
    """
    if operation not in ("get_object", "put_object"):
        raise ValueError(f"operation must be 'get_object' or 'put_object', got {operation!r}")
    if not 1 <= expiry_seconds <= 604800:
        raise ValueError("expiry_seconds must be between 1 and 604800 (7 days)")

    url = s3_client.generate_presigned_url(
        ClientMethod=operation,
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expiry_seconds,
    )
    return url


# ─────────────────────────────────────────────────────────────────────────────
# Upload a large file to S3 using multipart upload (for files > 100 MB)
# ─────────────────────────────────────────────────────────────────────────────

def multipart_upload(local_path: str, bucket: str, key: str, part_size_mb: int = 100) -> str:
    """
    Upload a large file to S3 using multipart upload.

    Splits the file into parts and uploads them in sequence.
    On failure, aborts the multipart upload to avoid storage charges.

    Args:
        local_path:    Path to the large local file
        bucket:        S3 bucket name
        key:           S3 destination key
        part_size_mb:  Size of each part in megabytes (min 5 MB, default 100 MB)

    Returns:
        S3 URI of the uploaded object

    Example:
        uri = multipart_upload('/data/large-dataset.csv', 'my-bucket', 'data/dataset.csv', part_size_mb=50)
    """
    if part_size_mb < 5:
        raise ValueError("part_size_mb must be at least 5 MB (AWS minimum)")

    part_size = part_size_mb * 1024 * 1024
    upload_id = None

    try:
        response = s3_client.create_multipart_upload(Bucket=bucket, Key=key)
        upload_id = response["UploadId"]
        parts = []
        part_number = 1

        with open(local_path, "rb") as f:
            while True:
                data = f.read(part_size)
                if not data:
                    break

                part_response = s3_client.upload_part(
                    Bucket=bucket,
                    Key=key,
                    UploadId=upload_id,
                    PartNumber=part_number,
                    Body=data,
                )
                parts.append({"PartNumber": part_number, "ETag": part_response["ETag"]})
                print(f"  Uploaded part {part_number} ({len(data) / 1024 / 1024:.1f} MB)")
                part_number += 1

        s3_client.complete_multipart_upload(
            Bucket=bucket,
            Key=key,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts},
        )
        print(f"Multipart upload complete: s3://{bucket}/{key} ({part_number - 1} parts)")
        return f"s3://{bucket}/{key}"

    except Exception:
        if upload_id:
            s3_client.abort_multipart_upload(Bucket=bucket, Key=key, UploadId=upload_id)
            print(f"Multipart upload aborted (upload_id={upload_id})")
        raise


# ─────────────────────────────────────────────────────────────────────────────
# Query S3 object content using S3 Select (filter CSV/JSON without downloading)
# ─────────────────────────────────────────────────────────────────────────────

def s3_select_query(
    bucket: str,
    key: str,
    sql_expression: str,
    input_format: str = "CSV",
    has_header: bool = True,
) -> Iterator[str]:
    """
    Run a SQL query against an S3 object using S3 Select.

    Returns only the matching rows without downloading the entire file.
    Supports CSV, JSON, and Parquet formats.

    Args:
        bucket:         S3 bucket name
        key:            S3 object key (CSV, JSON, or Parquet)
        sql_expression: SQL query (e.g. "SELECT * FROM s3object WHERE age > 30")
        input_format:   'CSV', 'JSON', or 'Parquet'
        has_header:     For CSV: treat first row as column headers

    Yields:
        Each result record as a string line

    Example:
        # Query a large CSV without downloading it
        for row in s3_select_query(
            'my-bucket',
            'data/users.csv',
            "SELECT name, email FROM s3object WHERE country = 'US'",
        ):
            print(row.strip())
    """
    if input_format == "CSV":
        input_serialization = {
            "CSV": {
                "FileHeaderInfo": "USE" if has_header else "NONE",
                "RecordDelimiter": "\n",
                "FieldDelimiter": ",",
            }
        }
    elif input_format == "JSON":
        input_serialization = {"JSON": {"Type": "LINES"}}
    elif input_format == "Parquet":
        input_serialization = {"Parquet": {}}
    else:
        raise ValueError(f"input_format must be CSV, JSON, or Parquet, got {input_format!r}")

    response = s3_client.select_object_content(
        Bucket=bucket,
        Key=key,
        ExpressionType="SQL",
        Expression=sql_expression,
        InputSerialization=input_serialization,
        OutputSerialization={"CSV": {}},
    )

    for event in response["Payload"]:
        if "Records" in event:
            yield event["Records"]["Payload"].decode("utf-8")
        elif "Stats" in event:
            stats = event["Stats"]["Details"]
            print(f"[S3 Select] Scanned: {stats['BytesScanned']} bytes, "
                  f"returned: {stats['BytesReturned']} bytes")
