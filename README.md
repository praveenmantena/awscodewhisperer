# AWS CodeWhisperer Examples

Practical examples, prompt templates, and best practices for using AWS CodeWhisperer (now part of **Amazon Q Developer**) to generate high-quality AWS code.

## Contents

```
examples/
  python/
    s3_operations.py        # S3 upload, download, presigned URLs, multipart
    lambda_handlers.py      # API Gateway, SQS, DynamoDB Streams, S3 Events
    dynamodb_operations.py  # PutItem, Query, transactions, GSI
  java/
    S3Operations.java       # SDK v2 Java examples
  javascript/
    api-client.js           # Lambda invoke, SQS, SNS with async/await

prompts/
  effective-prompts.md      # How to write comments that generate good code
  prompt-templates.md       # Copy-paste templates for common AWS patterns

tips/
  README.md                 # Keyboard shortcuts, language support, IDE setup
  security-best-practices.md # OWASP top 10, IAM least privilege, secrets
```

## Getting Started

### 1. Install the AWS Toolkit

**VS Code**: Install [AWS Toolkit](https://marketplace.visualstudio.com/items?itemName=AmazonWebServices.aws-toolkit-vscode)

**JetBrains**: Install [AWS Toolkit](https://plugins.jetbrains.com/plugin/11349-aws-toolkit) plugin

### 2. Sign In

Use a free **AWS Builder ID** (no AWS account required for basic use) or your company's **IAM Identity Center**.

### 3. Start Coding

CodeWhisperer activates automatically. As you type, suggestions appear inline. Press `Tab` to accept.

## Key Features

| Feature | Description |
|---------|-------------|
| **Inline suggestions** | Context-aware completions as you type |
| **Security scanning** | Detects OWASP Top 10 vulnerabilities in your code |
| **Reference tracking** | Flags suggestions matching open-source code with license info |
| **Custom training** | Enterprise: train on your own codebase (Amazon Q Developer) |
| **Multi-language** | Python, Java, JS/TS, Go, C#, Kotlin, Rust, HCL, and more |

## Quick Tips

1. **Name functions descriptively** — `upload_file_to_s3` beats `upload`
2. **Write a docstring first** — it acts as a specification
3. **Add step-by-step comments** for complex logic
4. **Include example input/output** in comments for data transforms
5. **Always review security** — run the built-in scanner before merging

## Example: Generating an S3 Upload

```python
def upload_file_to_s3(
    file_path: str,
    bucket_name: str,
    object_key: str,
) -> str:
    """
    Upload a local file to S3 and return the object URL.

    Uses multipart upload for files larger than 100MB.
    Sets server-side encryption to AES256.
    Returns the s3:// URL of the uploaded object.
    """
    # CodeWhisperer generates the full implementation here
```

## Resources

- [Amazon Q Developer docs](https://docs.aws.amazon.com/amazonq/latest/qdeveloper-ug/what-is.html)
- [Supported languages](https://docs.aws.amazon.com/codewhisperer/latest/userguide/language-ide-support.html)
- [Security scanning](https://docs.aws.amazon.com/codewhisperer/latest/userguide/security-scans.html)
