# Security

## API Key Storage
- **macOS Keychain**: All API keys stored via `keyring` library
- **Never in git**: `.env` files are gitignored and contain NO secrets
- **Never in database**: SQLite stores metadata only, never keys
- **Never logged**: API keys redacted from all log output

## Input Sanitization
- User topic input sanitized before LLM prompts
- HTML output sanitized via DOMPurify before rendering
- File paths validated against directory traversal

## Network Security
- Backend binds to `127.0.0.1` only (not public)
- CORS restricted to desktop app origin
- External API calls via HTTPS only

## Media Security
- Downloaded media scanned for valid image/video formats
- No executable content allowed in media cache
- Content-type validation before rendering

## Dependency Management
- Regular `npm audit` and `pip audit`
- Dependabot/Renovate for automated updates
- Lockfiles committed to ensure reproducible builds

## Reporting Vulnerabilities
Please report security issues via GitHub Security Advisories.
