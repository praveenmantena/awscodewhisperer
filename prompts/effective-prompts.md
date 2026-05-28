# Effective Prompts for AWS CodeWhisperer

Writing clear, specific comments is the key to getting high-quality suggestions from CodeWhisperer. This guide shows what works and why.

## Core Principle

CodeWhisperer generates code from context. The better the context (function signature + docstring/comment), the better the suggestion. Think of your comment as a specification, not just documentation.

---

## 1. Function Signature + Docstring

Provide the function signature and a docstring that states:
- **What** the function does
- **Parameters** with types
- **Return value**
- Any important **constraints** or **side effects**

### Bad (too vague)
```python
# upload file
def upload(file, bucket):
```

### Good
```python
def upload_file_to_s3(
    file_path: str,
    bucket_name: str,
    object_key: str,
    content_type: str = "application/octet-stream",
) -> str:
    """
    Upload a local file to S3 and return the public URL.

    Args:
        file_path: Absolute path to the local file.
        bucket_name: Target S3 bucket name.
        object_key: Destination key (path) within the bucket.
        content_type: MIME type for the uploaded object.

    Returns:
        The S3 URL of the uploaded object (s3://bucket/key format).

    Raises:
        FileNotFoundError: If file_path does not exist.
        botocore.exceptions.ClientError: On S3 API errors.
    """
```

---

## 2. Step-by-Step Inline Comments

For complex logic, add numbered inline comments before each logical step. CodeWhisperer follows the steps sequentially.

```python
def process_sqs_batch(event: dict) -> dict:
    results = {"batchItemFailures": []}

    for record in event["Records"]:
        try:
            # 1. Parse the JSON body from the SQS message
            # 2. Validate required fields: userId, action, timestamp
            # 3. Look up the user in DynamoDB using userId
            # 4. Apply the action based on action type (CREATE, UPDATE, DELETE)
            # 5. Write the result to the output DynamoDB table
            # 6. Log the successful processing with structured JSON
            pass
        except Exception as e:
            # Add to batch item failures so SQS retries only this message
            results["batchItemFailures"].append({"itemIdentifier": record["messageId"]})

    return results
```

---

## 3. Example Input/Output in Comments

Showing examples dramatically improves suggestion quality for data transformation functions.

```python
def flatten_cloudwatch_metrics(metric_data: list[dict]) -> list[dict]:
    """
    Flatten nested CloudWatch metric data into a flat list of data points.

    Input:
        [{"MetricName": "CPUUtilization", "Datapoints": [{"Timestamp": "...", "Value": 45.2}]}]

    Output:
        [{"metric": "CPUUtilization", "timestamp": "...", "value": 45.2}]
    """
```

---

## 4. Language-Specific Patterns

### Python
```python
# Use boto3 DynamoDB resource (not client) to query items where
# partition key is user_id and sort key begins_with 'ORDER#'
# Return list of Order dataclass instances
```

### Java
```java
// Create a Spring @Service that:
// - Injects SqsTemplate via constructor injection
// - Sends OrderCreatedEvent to queue "${order.events.queue}"
// - Wraps the send in try/catch, logs failures with SLF4J
// - Returns Optional<String> with the message ID on success
```

### JavaScript/TypeScript
```typescript
// Async function using AWS SDK v3 that:
// - Accepts a DynamoDB table name and partition key
// - Uses GetCommand with consistent read
// - Returns null if item not found
// - Throws typed error on DynamoDB errors
```

---

## 5. Best Practices

| Do | Don't |
|----|-------|
| Name functions with action verbs: `fetchUserById`, `publishOrderEvent` | Vague names: `doStuff`, `handle` |
| Include AWS service names in comments: "using SQS", "via S3 presigned URL" | Leave AWS context implicit |
| Mention error handling: "throw on 4xx", "retry 3 times" | Let error handling be guessed |
| Specify pagination: "paginate until NextToken is null" | Assume single-page responses |
| State the auth model: "using IAM role from environment" | Leave credentials unclear |

---

## 6. Triggering Suggestions

- **Alt+C** (or `Option+C` on Mac): manually trigger a suggestion
- Type `"""` after a function def to get a docstring suggestion
- Write `# TODO:` comments for task-based suggestions
- For tests: write `def test_` and describe the scenario in a comment above
