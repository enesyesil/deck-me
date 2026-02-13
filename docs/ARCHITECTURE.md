# Deck-Me Architecture

## Overview
Deck-Me is a macOS-native desktop application for AI-powered presentation creation. Users enter a topic, the system researches it, plans slides, fetches media, and renders a polished slide deck.

## System Diagram
```
┌─────────────────────────────────────────────────────────┐
│                    Desktop App (macOS)                   │
│              Electron/Tauri + Vite + React               │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP / WebSocket
                       ▼
┌─────────────────────────────────────────────────────────┐
│                   Backend (FastAPI)                       │
│                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────┐ │
│  │ Research  │  │ Planner  │  │ Renderer │  │ Exporter│ │
│  │ System   │  │          │  │(Reveal)  │  │ (PDF)   │ │
│  └────┬─────┘  └──────────┘  └──────────┘  └─────────┘ │
│       │                                                  │
│  ┌────▼─────┐                                           │
│  │ Providers │ OpenAI / Claude / Gemini                  │
│  └──────────┘                                           │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│              Storage (SQLite + Filesystem)                │
│   ~/.deck-me/data/  │  ~/.deck-me/media/  │  renders/   │
└─────────────────────────────────────────────────────────┘
```

## Key Principles
1. **Local-first**: Everything runs on the user's machine
2. **Provider-agnostic**: Swap AI providers via a common interface
3. **Visual-first**: Slides are planned with layout/media from the start
4. **Offline-capable**: Cached research and media for re-renders

## Data Flow
```
Topic → Research → Normalize → Plan Slides → Fetch Media → Render HTML → Export PDF
```

## Technology Stack
| Component    | Technology                    |
|-------------|-------------------------------|
| Desktop     | Electron/Tauri + React + Vite |
| Backend     | Python 3.11 + FastAPI         |
| Database    | SQLite + SQLAlchemy           |
| Research    | LangChain + Multi-provider    |
| Rendering   | Reveal.js                     |
| Export      | Playwright (headless PDF)     |
| Media       | Wikimedia Commons API         |
