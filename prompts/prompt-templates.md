# Prompt Templates for AWS CodeWhisperer

Copy-paste these comment templates to generate common AWS patterns.

---

## S3 Operations

```python
# Upload {file_path} to S3 bucket {bucket_name} with key {object_key}
# Set ContentType to {content_type} and ServerSideEncryption to AES256
# Return the ETag of the uploaded object

# Download object {object_key} from bucket {bucket_name}
# Stream to a local file at {destination_path}
# Return file size in bytes

# Generate a presigned URL for {object_key} in {bucket_name}
# URL should expire in {expiry_minutes} minutes
# Use GET method

# List all objects in {bucket_name} with prefix {prefix}
# Paginate using ContinuationToken until IsTruncated is False
# Return list of (key, size, last_modified) tuples
```

---

## DynamoDB

```python
# Put item into DynamoDB table {table_name}
# Item has partition key {pk_name} and sort key {sk_name}
# Use condition expression to fail if item already exists
# Return the consumed capacity

# Query DynamoDB table {table_name} using GSI {index_name}
# Partition key {gsi_pk} equals {value}
# Filter by {attribute} between {start} and {end}
# Return list of items, paginated with LastEvaluatedKey

# Atomic counter: increment {counter_attribute} in {table_name}
# Item identified by {pk_name}={pk_value}
# Return the new counter value

# Transactional write to {table_name}:
# 1. Put new order item with status=PENDING
# 2. Update user.orderCount with ADD 1
# 3. Condition: user.balance >= order.total
```

---

## Lambda Handlers

```python
# Lambda handler for API Gateway proxy event
# Route: {METHOD} {path}
# Validate request body against {schema}
# Call {service}.{method}() with parsed params
# Return 200 with JSON body or 400/500 with error message

# Lambda handler for SQS trigger
# Process up to {batch_size} messages per invocation
# Parse JSON body, call {processor}.process(record)
# Track failures in batchItemFailures for partial batch response
# Log each message ID and outcome with structured logging

# Lambda handler for S3 event (ObjectCreated)
# Extract bucket name and object key from event records
# Download the object, process it with {processor}
# Move processed file to {destination_bucket}/{destination_prefix}
```

---

## REST API Endpoints (FastAPI / Flask / Spring)

```python
# FastAPI endpoint: POST /api/{resource}
# Request body: {RequestModel} (validated with Pydantic)
# Require API key via X-API-Key header
# Call {service}.create_{resource}(data) in async context
# Return 201 {ResponseModel} on success, 409 if already exists

# FastAPI endpoint: GET /api/{resource}/{id}
# Path param: id (int)
# Use AsyncSession from dependency injection
# Return 404 if not found, otherwise {ResponseModel}
# Include related {child_resource} via joined load
```

---

## Kafka / SQS Event Publishing

```java
// Spring @Service method: publish {EventType} to Kafka topic "{topic-name}"
// Serialize event to JSON using ObjectMapper
// Set message key to {entity_id} for partition locality
// Handle SerializationException and KafkaProducerException
// Return CompletableFuture<SendResult<String, String>>
```

---

## Error Handling

```python
# Retry wrapper with exponential backoff
# Max {max_retries} attempts, initial delay {initial_ms}ms, factor {multiplier}
# Retry on {ExceptionTypes}
# Log each retry attempt with attempt number and error
# Raise last exception if all retries exhausted

# Global exception handler for FastAPI
# Handle ValidationError → 422 with field-level error detail
# Handle EntityNotFoundError → 404 with resource type and id
# Handle PermissionError → 403
# Handle all others → 500 with correlation ID from request state
```

---

## Infrastructure / Config

```python
# Read AWS Secrets Manager secret {secret_name} in region {region}
# Parse JSON string value into dataclass {ConfigClass}
# Cache the result for {ttl_seconds} seconds using functools.lru_cache
# Raise ConfigError if secret not found or JSON parse fails

# Assume IAM role {role_arn} using STS AssumeRole
# Session name: {session_name}
# Duration: {duration_seconds} seconds
# Return temporary credentials as dict with AccessKeyId, SecretAccessKey, SessionToken
```
