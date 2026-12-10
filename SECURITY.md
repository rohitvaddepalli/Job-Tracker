# Security Policy

## Built-In Security Guarantees

- **Encrypted Credentials:** Google OAuth `access_token` / `refresh_token` and user-configured LLM/OAuth secrets (`IntegrationConfig`) are encrypted at rest using Fernet symmetric encryption (`TOKEN_ENCRYPTION_KEY`).
- **Least-Privilege Gmail Scope:** Only `https://www.googleapis.com/auth/gmail.readonly` is requested.
- **No Raw Email Persistence:** Email HTML/text is stripped in worker memory and discarded immediately after structured extraction.
- **HttpOnly Auth Cookies:** JWT access and refresh tokens are stored in `HttpOnly`, `SameSite=Lax` cookies.

## Reporting a Vulnerability

If you discover a security vulnerability, please **do not** open a public GitHub issue. Report it privately through [GitHub Security Advisories](https://github.com/rohitvaddepalli/Job-Tracker/security/advisories/new) so it can be patched before public disclosure.
