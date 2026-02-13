# UI/UX Guide

## Design Language
- **Notion-inspired**: Clean, minimal, content-focused
- **Dark/Light modes**: System-aware with manual toggle
- **Typography**: Inter (headings), Inter (body), JetBrains Mono (code)

## Layout
```
┌──────────────────────────────────────┐
│  Sidebar (220px)  │  Main Content    │
│                   │                  │
│  Navigation       │  Dynamic view    │
│  Quick actions    │  based on route  │
│                   │                  │
└──────────────────────────────────────┘
```

## Core Views
1. **Home**: Recent decks, quick create
2. **Research**: Topic input, provider picker, progress
3. **Planner**: Slide outline, drag-and-drop reorder
4. **Preview**: Live Reveal.js preview with controls
5. **Export**: Format selection, download
6. **Settings**: API keys, themes, preferences

## Component Standards
- All interactive elements have `data-testid` attributes
- Consistent spacing: 8px grid
- Animations: 200ms ease-in-out default
- Focus states: Visible keyboard focus rings
- Loading states: Skeleton screens, not spinners

## Color Tokens
| Token              | Light         | Dark          |
|--------------------|---------------|---------------|
| --bg-primary       | #FFFFFF       | #1A1A2E       |
| --bg-secondary     | #F7F7F5       | #16213E       |
| --text-primary     | #37352F       | #EAEAEA       |
| --text-secondary   | #787774       | #A0A0A0       |
| --accent           | #2F81F7       | #E94560       |
| --border           | #E3E3E0       | #2A2A4A       |
