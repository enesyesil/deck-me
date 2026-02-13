# 🎴 Deck-Me

> AI-powered presentation creator for macOS — type a topic, get a polished slide deck.

## What is Deck-Me?

Deck-Me is a local-first macOS desktop application that transforms any topic into a beautiful, research-backed presentation. It uses AI to research your topic, plan visually compelling slides, fetch relevant media, and render a presentation-ready deck.

## ✨ Features

- **AI Research** — Multi-provider research (OpenAI, Claude*, Gemini*) with depth control
- **Visual-first Planning** — Slides designed with layout and media in mind from the start
- **Smart Media** — Auto-fetches licensed images from Wikimedia Commons
- **Beautiful Themes** — Modern dark, light, corporate, academic, and creative themes
- **Live Preview** — Real-time Reveal.js presentation preview
- **PDF Export** — High-quality PDF export for sharing
- **Secure** — API keys stored in macOS Keychain, never in plain text

_*Claude and Gemini providers are planned for future releases._

## 🚀 Quick Start

```bash
# Clone
git clone https://github.com/<org>/deck-me.git
cd deck-me

# Install
make install

# Configure
cp .env.example .env
make setup-keys        # Store API keys in Keychain

# Run
make dev               # Start backend + desktop app
```

## 📁 Project Structure

```
deck-me/
├── apps/desktop/      # macOS desktop app (Electron/Tauri)
├── packages/
│   ├── backend/       # FastAPI backend
│   ├── research/      # Multi-provider research system
│   ├── planner/       # Slide planning engine
│   ├── renderer/      # Reveal.js renderer
│   └── shared/        # Shared types & contracts
├── docs/              # Project documentation
├── agents/            # LLM agent instructions
└── infra/             # Docker & CI/CD configs
```

## 📖 Documentation

| Doc | Description |
|-----|-------------|
| [Architecture](docs/ARCHITECTURE.md) | System overview & design |
| [Data Models](docs/DATA_MODELS.md) | Core data schemas |
| [Dev Setup](docs/DEV_SETUP.md) | Local development guide |
| [API Reference](docs/API.md) | Backend API endpoints |
| [UI Guide](docs/UI_GUIDE.md) | Design system & components |
| [Security](docs/SECURITY.md) | Security practices |

## 🛠 Tech Stack

| Component | Technology |
|-----------|------------|
| Desktop   | Electron/Tauri + React + Vite |
| Backend   | Python 3.11 + FastAPI |
| Database  | SQLite + SQLAlchemy |
| Research  | LangChain + OpenAI |
| Rendering | Reveal.js |
| Export    | Playwright (PDF) |
| Media     | Wikimedia Commons API |

## 📄 License

MIT — see [LICENSE](LICENSE) for details.
