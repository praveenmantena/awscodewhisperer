# CodeWhisperer Tips & Tricks

## Keyboard Shortcuts

| Action | VS Code | JetBrains |
|--------|---------|-----------|
| Accept suggestion | `Tab` | `Tab` |
| Reject suggestion | `Esc` | `Esc` |
| Next suggestion | `Alt+]` / `Option+]` | `Alt+]` |
| Previous suggestion | `Alt+[` / `Option+[` | `Alt+[` |
| Trigger manually | `Alt+C` / `Option+C` | `Alt+C` |
| Open full list | `Alt+C` (hold) | — |

---

## Getting Better Suggestions

### 1. Write the function signature first
CodeWhisperer uses the signature to infer intent. Always write `def my_function(param: Type) -> ReturnType:` before the body.

### 2. Use descriptive names
`upload_file_to_s3_with_retry` generates better code than `upload`.

### 3. Comment before coding
Write a comment describing what the next block should do. CodeWhisperer reads the comment as instructions.

### 4. Let it complete imports
Start with `import boto3` or `from aws_cdk import` — CodeWhisperer will suggest the specific submodules you need.

### 5. Use it for boilerplate
CodeWhisperer excels at: SDK client setup, IAM policy JSONs, CloudFormation resource snippets, test fixtures, try/except around AWS calls.

---

## Security Scanning

CodeWhisperer includes a built-in security scanner that checks for:

- **Hardcoded credentials** — API keys, passwords, access key IDs in source
- **SQL injection** — unsanitised string interpolation in queries
- **OS command injection** — `os.system` / `subprocess` with user input
- **Path traversal** — unvalidated file paths
- **SSRF** — user-controlled URLs in HTTP client calls
- **Insecure cryptography** — MD5/SHA1 for passwords, weak key sizes
- **Open redirects** — unvalidated redirect destinations

### Running a scan

- **VS Code**: `CodeWhisperer` panel → `Run Security Scan`
- **JetBrains**: Tools → `Amazon CodeWhisperer` → `Run Security Scan`
- **CLI**: `aws codewhisperer start-code-analysis`

Scan results include CWE references and recommended fixes.

---

## Reference Tracker

When CodeWhisperer suggests code that references an open-source library, it shows a **reference** annotation with:
- The library name and license
- The percentage match

You can configure reference tracking in settings to:
- Block suggestions with GPL/AGPL licenses
- Allow only permissive licenses (MIT, Apache 2.0, BSD)

---

## Language Support

| Language | Suggestion quality |
|----------|--------------------|
| Python | ★★★★★ |
| Java | ★★★★★ |
| JavaScript/TypeScript | ★★★★☆ |
| Go | ★★★★☆ |
| C# | ★★★★☆ |
| Kotlin | ★★★☆☆ |
| Rust | ★★★☆☆ |
| HCL (Terraform) | ★★★☆☆ |
| CloudFormation YAML | ★★★★☆ |

---

## IDE Setup

### VS Code
1. Install **AWS Toolkit** extension
2. Sign in with AWS Builder ID (free) or IAM Identity Center
3. CodeWhisperer activates automatically in supported file types

### JetBrains (IntelliJ, PyCharm, etc.)
1. Install **AWS Toolkit** plugin
2. Go to `Settings → AWS → CodeWhisperer`
3. Sign in and enable automatic suggestions

---

## Customization (Enterprise)

AWS CodeWhisperer Professional supports **custom code training** on your internal codebase:
- Point it at a private S3 bucket or CodeCommit repo
- Generates suggestions aligned with your team's conventions
- Available in the **Amazon Q Developer** tier
