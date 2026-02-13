# Architecture Decision Records

## ADR-001: Local-first Architecture
- **Date**: 2026-02-10
- **Status**: Accepted
- **Context**: Deck-Me needs to handle sensitive API keys and research data
- **Decision**: Run backend locally on user's machine, store data in `~/.deck-me/`
- **Consequences**: No cloud infrastructure needed initially; limits collaboration features

## ADR-002: Multi-provider Research System
- **Date**: 2026-02-10
- **Status**: Accepted
- **Context**: Users may prefer different AI providers or want to compare results
- **Decision**: Abstract research behind a `ResearchProvider` interface; start with OpenAI
- **Consequences**: More initial engineering; future-proof for Claude, Gemini, etc.

## ADR-003: Reveal.js for Rendering
- **Date**: 2026-02-10
- **Status**: Accepted
- **Context**: Need a mature, customizable slide rendering engine
- **Decision**: Use Reveal.js for HTML-based slide rendering
- **Consequences**: Rich ecosystem, easy theming; PDF export requires headless browser

## ADR-004: SQLite for Storage
- **Date**: 2026-02-10
- **Status**: Accepted
- **Context**: Local-first app needs embedded database with no external dependencies
- **Decision**: Use SQLite with SQLAlchemy ORM and Alembic migrations
- **Consequences**: Zero-config setup; limitations on concurrent writes (acceptable for single-user)

## ADR-005: macOS Keychain for Secrets
- **Date**: 2026-02-10
- **Status**: Accepted
- **Context**: API keys must be stored securely, never in plain text or git
- **Decision**: Use macOS Keychain via `keyring` Python library
- **Consequences**: Platform-specific; will need alternatives for Linux/Windows (future)
