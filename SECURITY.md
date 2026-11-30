# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 1.0.x | Yes |
| < 1.0 | No |

## Reporting a Vulnerability

If you discover a security vulnerability in this repository:

1. **Do NOT open a public GitHub issue** for undisclosed vulnerabilities.
2. Submit a private report via GitHub Security Advisories (`Security -> Advisories -> Report a vulnerability`).
3. Include affected file paths, line numbers, reproduction steps, and estimated severity.
4. Initial acknowledgement will be provided within **48 hours**.

## Security Controls

- **Secret Hygiene**: `.env`, `.env.*`, and private keys (`*.pem`, `*.key`) are excluded via `.gitignore`. Zero credentials are stored in source control.
- **SQL Injection & Path Traversal Prevention**: All database queries use parameterized SQLite bindings (`?`), and HTTP CSV selection is strictly confined to the repository workspace via `resolve_workspace_csv_path`.
- **Automated Scanning**: Weekly Dependabot updates (`semver-major` ignored), Semgrep SAST, and Trivy container image vulnerability scanning in CI.
- **Container Hardening**: Multi-stage `python:3.11-slim` Docker builds running as non-root `appuser`.
