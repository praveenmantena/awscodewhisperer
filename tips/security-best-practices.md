# Security Best Practices for AI-Generated Code

AI code generation tools like CodeWhisperer are powerful, but generated code requires the same security review as human-written code. This guide covers the most important things to check.

---

## 1. Never Accept Hardcoded Credentials

AI models may generate plausible-looking but insecure credential patterns.

### Bad (reject this)
```python
s3_client = boto3.client(
    "s3",
    aws_access_key_id="AKIAIOSFODNN7EXAMPLE",
    aws_secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
)
```

### Good (use IAM roles or environment variables)
```python
# Use IAM role attached to EC2/Lambda/ECS task — no credentials in code
s3_client = boto3.client("s3")

# Or via environment variables loaded at runtime
s3_client = boto3.client(
    "s3",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)
```

**Rule**: If you see a literal that looks like `AKIA...` or a 40-char hex string — reject it.

---

## 2. Input Validation at Boundaries

AI-generated handlers often skip validation. Always add it at system boundaries.

```python
# Generated code (missing validation)
@app.route("/user/<user_id>")
def get_user(user_id):
    return db.query(f"SELECT * FROM users WHERE id = {user_id}")

# Secure version
@app.route("/user/<int:user_id>")
def get_user(user_id: int):
    if user_id <= 0:
        abort(400, "Invalid user ID")
    user = User.query.get(user_id)  # parameterised query via ORM
    if not user:
        abort(404)
    return user.to_dict()
```

**Check for**: SQL injection, path traversal (`../`), SSRF (user-controlled URLs), command injection.

---

## 3. IAM Least Privilege

Generated IAM policies often use broad wildcards. Always tighten them.

```json
// Generated (too broad)
{
  "Effect": "Allow",
  "Action": "s3:*",
  "Resource": "*"
}

// Secure: scope to specific bucket and actions
{
  "Effect": "Allow",
  "Action": ["s3:GetObject", "s3:PutObject"],
  "Resource": "arn:aws:s3:::my-app-bucket/*"
}
```

---

## 4. Dependency Scanning

AI-generated `requirements.txt` / `package.json` may include outdated packages with known CVEs.

```bash
# Python
pip install pip-audit
pip-audit -r requirements.txt

# Node.js
npm audit

# Java (Maven)
mvn org.owasp:dependency-check-maven:check
```

Run dependency scanning in CI/CD on every PR.

---

## 5. OWASP Top 10 Checklist for Generated Code

| # | Vulnerability | What to check |
|---|---------------|---------------|
| A01 | Broken Access Control | Are endpoints behind auth? Are IDOR paths validated? |
| A02 | Cryptographic Failures | Is user data encrypted at rest? Is TLS enforced? |
| A03 | Injection | Are all DB queries parameterised? Is user input sanitised? |
| A04 | Insecure Design | Does the design assume breach? Are secrets in Secrets Manager? |
| A05 | Security Misconfiguration | Are debug endpoints disabled in prod? |
| A06 | Vulnerable Components | Are dependencies up to date? |
| A07 | Auth/Session Failures | Are JWTs validated? Are sessions invalidated on logout? |
| A08 | Software Integrity | Are CI/CD artifacts signed? Are third-party scripts SRI-hashed? |
| A09 | Logging Failures | Are security events logged? Are logs immutable? |
| A10 | SSRF | Are outbound HTTP requests to user-supplied URLs blocked? |

---

## 6. Secrets Management

Never store secrets in environment variables in production. Use AWS Secrets Manager or Parameter Store.

```python
import boto3
import json
from functools import lru_cache

@lru_cache(maxsize=1)
def get_db_credentials() -> dict:
    client = boto3.client("secretsmanager")
    secret = client.get_secret_value(SecretId="prod/myapp/db")
    return json.loads(secret["SecretString"])
```

---

## 7. Code Review Checklist for AI-Generated Code

Before merging AI-generated code:

- [ ] No hardcoded credentials or API keys
- [ ] All user inputs are validated and sanitised
- [ ] Database queries use parameterised statements or ORMs
- [ ] IAM permissions are scoped to minimum required actions
- [ ] Error messages don't leak stack traces or internal paths to users
- [ ] HTTP endpoints require appropriate authentication
- [ ] Sensitive data is not logged
- [ ] Dependencies are checked against known CVEs
- [ ] Security scan (`CodeWhisperer Scan` or `Bandit`) shows no critical issues
