# 11 — Security: Secrets, Sandboxing & Input Safety

> Security practices for Deck-Me.  
> Covers API key storage, input sanitization, dependency security, and sandboxing.

---

## 1) API Key Storage (macOS Keychain)

### Storage Location
Keys are stored in **macOS Keychain** via the `keyring` Python library.  
**NEVER** in `.env`, config files, database, or code.

### Service Name Convention
All keys use the service name `deck-me`:

| Key Name             | Keyring Entry                      | Used By                |
|----------------------|------------------------------------|------------------------|
| OpenAI API key       | `deck-me:openai_api_key`           | `openai_provider.py`   |
| Anthropic API key    | `deck-me:anthropic_api_key`        | `claude_provider.py`   |
| Google AI API key    | `deck-me:google_api_key`           | `gemini_provider.py`   |

### Wrapper (`app/utils/secrets.py`)
```python
import keyring

SERVICE = "deck-me"

def get_api_key(provider: str) -> str | None:
    """Get API key from macOS Keychain. Returns None if not set."""
    return keyring.get_password(SERVICE, f"{provider}_api_key")

def set_api_key(provider: str, key: str) -> None:
    """Store API key in macOS Keychain."""
    if not key or len(key) < 10:
        raise ValueError("API key appears too short")
    keyring.set_password(SERVICE, f"{provider}_api_key", key)

def delete_api_key(provider: str) -> None:
    """Remove API key from macOS Keychain."""
    try:
        keyring.delete_password(SERVICE, f"{provider}_api_key")
    except keyring.errors.PasswordDeleteError:
        pass  # Already deleted
```

### User Setup
```bash
# Interactive setup (recommended)
cd apps/backend
python3 -c "
from app.utils.secrets import set_api_key
import getpass
key = getpass.getpass('Enter your OpenAI API key: ')
set_api_key('openai', key)
print('✅ Stored in macOS Keychain')
"
```

---

## 2) What MUST NEVER Be Committed

| Item                     | Where It Lives          | Enforced By          |
|--------------------------|-------------------------|----------------------|
| API keys                 | macOS Keychain          | `secrets.py` wrapper |
| `.env` file              | Local only              | `.gitignore`         |
| `data/` directory        | Local only              | `.gitignore`         |
| `deck-me.db`             | `data/`                 | `.gitignore`         |
| Raw LLM responses        | `data/research/`        | `.gitignore`         |
| User-specific paths      | Nowhere in code         | Code review          |

### `.gitignore` entries
```gitignore
.env
.env.*
data/
*.db
*.db-journal
*.db-wal
apps/backend/.venv/
apps/frontend/node_modules/
apps/frontend/.next/
apps/frontend/out/
__pycache__/
*.pyc
.DS_Store
```

---

## 3) Input Sanitization

### Research Topic
```python
# In ResearchRunRequest validator
import re

@field_validator("topic")
@classmethod
def sanitize_topic(cls, v: str) -> str:
    # Strip HTML/script tags
    v = re.sub(r'<[^>]+>', '', v)
    # Limit length
    if len(v) > 500:
        v = v[:500]
    # Strip dangerous characters
    v = v.strip()
    return v
```

### HTML Rendering (XSS Prevention)
- All user-supplied text in Reveal.js templates uses **Jinja2 autoescaping**
- Media file paths are sanitized to prevent directory traversal
- Speaker notes are HTML-escaped before rendering

### File Path Safety
```python
# In utils/paths.py
from pathlib import Path

def safe_path(base: Path, user_input: str) -> Path:
    """Ensure path stays within base directory."""
    resolved = (base / user_input).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise ValueError(f"Path traversal detected: {user_input}")
    return resolved
```

---

## 4) Dependency Security

### Python
```bash
# Audit dependencies
pip-audit

# Pin exact versions in production
uv pip compile pyproject.toml -o requirements.lock
```

### Node.js
```bash
# Audit dependencies
pnpm audit

# Update vulnerable packages
pnpm audit --fix
```

### CI Check
```yaml
# .github/workflows/ci.yml
- name: Security audit (Python)
  run: pip-audit --requirement requirements.lock

- name: Security audit (Node)
  run: cd apps/frontend && pnpm audit --audit-level=high
```

---

## 5) Network Security

### Backend Binding
- Development: `127.0.0.1:8000` (localhost only)
- **NEVER** bind to `0.0.0.0` in development
- CORS whitelist: `tauri://localhost`, `http://localhost:3000`

### Outbound Connections
| Destination              | Purpose           | Data Sent           |
|--------------------------|-------------------|---------------------|
| `api.openai.com`         | Research LLM call | Topic + prompt      |
| `commons.wikimedia.org`  | Media search      | Search query        |
| `cdn.jsdelivr.net`       | Reveal.js assets  | None (GET only)     |

**No telemetry. No analytics. No phoning home.**

---

## 6) Logging Safety

### What to Log
- Request IDs, timestamps, durations
- Provider name, model name
- Token counts, estimated costs
- Error codes and messages

### What to NEVER Log
- API keys (even partially)
- Full prompt content (may contain user data)
- Full LLM responses (too large, may contain sensitive content)
- User file paths with home directory
