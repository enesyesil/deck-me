# Development Setup

## Prerequisites
- **macOS** 13+ (Ventura or later)
- **Python** 3.11+ (via `pyenv` or Homebrew)
- **Node.js** 20+ (via `nvm` or Homebrew)
- **pnpm** (for Node workspace management)
- **Docker** (optional, for containerized development)

## Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/<org>/deck-me.git
cd deck-me
```

### 2. Install Dependencies
```bash
make install
```

### 3. Configure Environment
```bash
cp .env.example .env
# Edit .env with your configuration (ports, paths — NOT API keys)
```

### 4. Set API Keys (Secure)
```bash
# Keys are stored in macOS Keychain, not .env
make setup-keys
# Follow prompts to enter your OpenAI API key
```

### 5. Start Development
```bash
# Terminal 1: Backend
make dev-backend

# Terminal 2: Desktop App
make dev-desktop
```

### 6. Verify
- Backend API docs: http://localhost:8000/docs
- Desktop app: Opens automatically

## Database
```bash
make db-init    # Initialize database
make db-migrate # Run migrations
make db-reset   # Reset database (WARNING: deletes data)
```

## Testing
```bash
make test          # Run all tests
make test-backend  # Backend tests only
make test-frontend # Frontend tests only
make lint          # Lint all code
```
