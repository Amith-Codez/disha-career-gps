# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `main` (0.1.x) | Yes |

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.
Instead, report security issues privately to the repository maintainer with:

1. A clear description of the issue and affected component/endpoint.
2. Steps to reproduce or a minimal proof of concept.
3. Potential impact assessment.

Reports are reviewed within 72 hours, and verified issues are patched on `main`.

## Security Controls in Disha

- **Zero Secrets in Source:** `GEMINI_API_KEY` is read exclusively from environment variables (`app/config.py`). `.env` and `.env.*` are git-ignored.
- **Strict Input Validation & Sanitisation:** All `/api/*` request bodies use Pydantic v2 models with `extra="forbid"`, explicit numeric ranges, and length caps (`app/schemas.py`). Free text is stripped of HTML tags and control characters (`app/security.py`).
- **Prompt-Injection Isolation:** Untrusted student text (`name`, `note`) is wrapped inside `<student_note>...</student_note>` delimiters with explicit system instructions treating tag contents strictly as data (`app/ai/gemini.py`). The LLM cannot modify scores, dates, or routes.
- **HTTP Security Headers & CSP:** Every response carries `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `X-Frame-Options: DENY` (`app/security.py`, `vercel.json`).
- **Abuse Protection:** Sliding-window per-IP rate limiting (`30 req/min` → HTTP `429`) on `/api/*` (`app/ratelimit.py`) and `32 KB` request body size enforcement (HTTP `413`).
- **Safe Frontend DOM:** Zero `innerHTML`, `outerHTML`, `eval`, `document.write`, inline `<script>`, or inline `style` usage (`tests/test_frontend.py`).
- **Least-Privilege Runtime:** Docker image runs as a dedicated non-root user (`disha`) with no dev dependencies.
