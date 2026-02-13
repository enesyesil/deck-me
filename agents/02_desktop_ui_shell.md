# 02 — Desktop UI Shell (macOS)

> Implementation guide for the Tauri + Next.js desktop application shell.  
> Covers technology choices, component architecture, state management, IPC, and every view.

---

## 1) Technology Decisions

| Concern          | Choice                  | Why                                             |
|------------------|-------------------------|-------------------------------------------------|
| Shell            | **Tauri 2.x**           | Rust-based, 5 MB binary, native WebView, no Chromium bundling |
| UI framework     | **Next.js 14** (App Router) | Server components for layout, client for interactive |
| State            | **Zustand 4.x**         | Simple, minimal boilerplate, TypeScript-native  |
| Server state     | **React Query 5**       | Caching, polling, retry, background refetch     |
| Styling          | **Tailwind CSS 3.4**    | Utility-first, design tokens via `tailwind.config.ts` |
| Primitives       | **Radix UI**            | Accessible, unstyled – Dialog, DropdownMenu, Toast, Select |
| Drag & Drop      | **@dnd-kit/core**       | Modern, accessible drag-and-drop for slide reorder |
| Icons            | **Lucide React**        | Clean, consistent icon set                      |
| Fonts            | **Inter** (Google Fonts)| Clean sans-serif, loaded via `next/font`        |

---

## 2) Application Layout

```
┌──────────────────────────────────────────────────────────────┐
│ ┌────────────────┐ ┌──────────────────────────────────────┐  │
│ │                │ │ TopBar                               │  │
│ │   Sidebar      │ │ ┌─ breadcrumb ──────── ⌘K search ─┐ │  │
│ │   (220px)      │ │ └──────────────────────────────────┘ │  │
│ │                │ ├──────────────────────────────────────┤  │
│ │ ┌────────────┐ │ │                                      │  │
│ │ │ 🏠 Home    │ │ │        Main Content Area             │  │
│ │ │ 🔬 Research│ │ │                                      │  │
│ │ │ 📊 Decks   │ │ │   (Route-based, renders page.tsx)    │  │
│ │ │ ⚙️ Settings│ │ │                                      │  │
│ │ └────────────┘ │ │                                      │  │
│ │                │ │                                      │  │
│ │ ── Recent ──── │ │                                      │  │
│ │ Deck: "AI..."  │ │                                      │  │
│ │ Deck: "ML..."  │ │                                      │  │
│ │                │ │                                      │  │
│ └────────────────┘ └──────────────────────────────────────┘  │
│ ┌────────────────────────────────────────────────────────────┐│
│ │ Status bar: connection status · backend version · hotkeys ││
│ └────────────────────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────────────┘
```

---

## 3) View Specifications

### 3.1 Home View (`/`)
**Purpose**: Landing page, quick actions, recent decks.

**Components:**
```
HomeView
├── WelcomeHero          # Greeting + "Create New Deck" CTA
├── QuickActions         # Cards: "New Research", "Open Recent", "Settings"
├── RecentDecksList      # Last 10 decks, each with title, date, status badge
│   └── DeckCard         # Clickable → navigates to /decks/[id]
│       ├── Thumbnail    # Mini preview of first slide
│       ├── Title
│       ├── Date         # "2 hours ago" (relative)
│       └── StatusBadge  # "Draft", "Complete", "Error"
└── EmptyState           # Shown when no decks exist
```

**Data:**
- `GET /api/v1/decks?limit=10&sort=created_at:desc` via React Query
- 30-second background refetch

### 3.2 Research View (`/research`)
**Purpose**: Input topic, configure research, monitor progress.

**Components:**
```
ResearchView
├── TopicForm
│   ├── TopicInput          # textarea, min 5 chars, placeholder: "Enter a topic..."
│   ├── AudiencePicker      # Radix Select: undergrad | general | expert
│   ├── TonePicker          # Radix Select: academic_storytelling | neutral | concise
│   ├── ScopeSection        # Collapsible
│   │   ├── TimeRangeInput
│   │   ├── GeographyInput
│   │   ├── MustCoverTags   # tag input for must-cover topics
│   │   └── ExcludeTags     # tag input for exclusions
│   ├── OutputPrefsSection  # Collapsible
│   │   ├── VisualDensityPicker   # high | med | low
│   │   ├── TextDensityPicker     # low | med | high
│   │   ├── MaxSectionsSlider     # 5–30, default 20
│   │   └── IncludeCitations      # toggle
│   ├── ProviderPicker
│   │   ├── ProviderSelect  # openai (only active one initially)
│   │   ├── ModelSelect     # populated per provider
│   │   └── BudgetSection   # maxSeconds, maxOutputTokens
│   └── SubmitButton        # "Start Research" — disabled until topic >= 5 chars
│
├── ProgressTracker         # Shown after submit
│   ├── ProgressBar         # 0–100%, animated
│   ├── StageLabel          # "Searching...", "Synthesizing..."
│   ├── StageMessage        # Detailed status from WS
│   ├── ElapsedTimer        # "1m 23s"
│   ├── CancelButton        # POST /api/v1/research/:id/cancel
│   └── ErrorDisplay        # If status === "error"
│       ├── ErrorMessage
│       ├── RecoveryHint
│       └── RetryButton
│
└── ResearchComplete        # Shown when done
    ├── SnapshotSummary     # Title, summary, section count, source count
    ├── SectionList         # Expandable sections
    ├── CitationsList       # Linked citations
    └── CreateDeckButton    # "Plan Slides →" navigates to /decks/new?snapshot=<id>
```

**WebSocket Integration:**
```typescript
// hooks/useResearch.ts
const ws = useWebSocket(`ws://127.0.0.1:8000/ws/progress`);

// Listen for progress updates
ws.onMessage((msg) => {
  if (msg.type === "research_progress" && msg.id === researchRunId) {
    setProgress(msg.progress);
    setStage(msg.stage);
    setMessage(msg.message);
  }
});
```

### 3.3 Deck Planner View (`/decks/[id]`)
**Purpose**: View and edit slide plan, reorder slides, trigger render.

**Components:**
```
PlannerView
├── DeckHeader
│   ├── DeckTitle          # Editable inline
│   ├── ThemePicker        # Radix Select with theme previews
│   └── Actions            # "Preview" button, "Export" button
│
├── SlideOutline           # Main content area
│   ├── DndContext         # @dnd-kit wrapper
│   └── SlideCard[]        # Drag-and-drop sortable
│       ├── DragHandle     # ⠿ grip icon
│       ├── SlideIndex     # "01", "02", etc.
│       ├── SlideType      # Badge: title | content | timeline | map | bibliography
│       ├── SlideTitle     # Editable inline
│       ├── BulletList     # Editable bullet points
│       ├── VisualSlots    # Thumbnail previews of resolved media
│       ├── ExpandToggle   # Show speaker notes, visual details
│       └── DeleteButton   # Remove slide (with confirmation)
│
├── AddSlideButton         # "+ Add Slide" at bottom
│
└── PlannerSidebar         # Right sidebar (360px)
    ├── SnapshotSummary    # Source research overview
    ├── UnusedSections     # Research sections not yet in slides
    └── ConstraintsPanel   # Max slides, words-per-slide, visual density
```

### 3.4 Preview View (`/decks/[id]/preview`)
**Purpose**: Live Reveal.js presentation preview.

**Components:**
```
PreviewView
├── PreviewToolbar
│   ├── BackButton         # ← Back to planner
│   ├── SlideCounter       # "3 / 15"
│   ├── ThemeSwitcher      # Quick theme swap
│   ├── PresentButton      # Full-screen presentation mode
│   └── ExportButton       # Export dropdown (PDF)
│
├── RevealEmbed            # iframe loading rendered HTML
│   └── <iframe src="http://127.0.0.1:8000/api/v1/decks/{id}/preview.html" />
│
└── SpeakerNotes           # Panel below/beside (toggleable)
    ├── CurrentSlideNotes
    └── NextSlidePreview   # Thumbnail of next slide
```

### 3.5 Settings View (`/settings`)
**Purpose**: API keys, app preferences, theme management.

**Components:**
```
SettingsView
├── APIKeysSection
│   ├── OpenAIKeyInput     # masked input, "Change" button
│   ├── ClaudeKeyInput     # disabled, "Coming soon" label
│   ├── GeminiKeyInput     # disabled, "Coming soon" label
│   └── KeyStatusIndicator # ✅ configured / ❌ not set
│
├── PreferencesSection
│   ├── DefaultProvider    # Select
│   ├── DefaultDepth       # Select
│   ├── DefaultTheme       # Select with preview
│   └── DataDirPath        # Display only (shows DATA_DIR path)
│
├── AppearanceSection
│   ├── ColorMode          # System / Light / Dark
│   └── SidebarCollapse    # Toggle
│
└── AboutSection
    ├── Version            # From backend /health
    ├── LicenseLink
    └── GitHubLink
```

---

## 4) State Management

### Global State (`stores/appStore.ts`)
```typescript
import { create } from 'zustand';

interface AppState {
  // Navigation
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;

  // Active research
  activeResearchId: string | null;
  setActiveResearch: (id: string | null) => void;

  // Active deck
  activeDeckId: string | null;
  setActiveDeck: (id: string | null) => void;

  // Connection status
  backendConnected: boolean;
  setBackendConnected: (connected: boolean) => void;
}
```

### Settings State (`stores/settingsStore.ts`)
```typescript
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface SettingsState {
  colorMode: 'system' | 'light' | 'dark';
  defaultProvider: string;
  defaultDepth: string;
  defaultTheme: string;
}
```
Persisted to `localStorage` — survives app restarts.

### Server State (React Query)
```typescript
// hooks/useResearch.ts
export function useResearchRun(id: string) {
  return useQuery({
    queryKey: ['research', id],
    queryFn: () => api.get(`/research/${id}`),
    refetchInterval: (data) => data?.status === 'running' ? 2000 : false,
  });
}
```

---

## 5) API Client (`lib/api.ts`)

```typescript
const API_BASE = 'http://127.0.0.1:8000/api/v1';

class ApiClient {
  private base: string;

  constructor(base: string = API_BASE) {
    this.base = base;
  }

  async get<T>(path: string): Promise<ApiResponse<T>> {
    const res = await fetch(`${this.base}${path}`);
    const json = await res.json();
    if (!json.ok) throw new ApiError(json.error);
    return json.data;
  }

  async post<T>(path: string, body: unknown): Promise<ApiResponse<T>> {
    const res = await fetch(`${this.base}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const json = await res.json();
    if (!json.ok) throw new ApiError(json.error);
    return json.data;
  }
}

export const api = new ApiClient();
```

---

## 6) Tauri Configuration (`src-tauri/tauri.conf.json`)

Key settings:
```json
{
  "productName": "Deck-Me",
  "identifier": "com.deck-me.app",
  "build": {
    "frontendDist": "../out",
    "devUrl": "http://localhost:3000",
    "beforeDevCommand": "pnpm dev",
    "beforeBuildCommand": "pnpm build"
  },
  "app": {
    "windows": [
      {
        "title": "Deck-Me",
        "width": 1280,
        "height": 800,
        "minWidth": 900,
        "minHeight": 600,
        "resizable": true,
        "fullscreen": false
      }
    ]
  },
  "bundle": {
    "active": true,
    "targets": ["dmg", "app"],
    "icon": ["icons/icon.icns"],
    "macOS": {
      "minimumSystemVersion": "13.0"
    }
  }
}
```

---

## 7) Tauri Backend Spawner (`src-tauri/src/main.rs`)

```rust
use std::process::Command;
use tauri::Manager;

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            // Spawn the FastAPI backend as a child process
            let backend = Command::new("python3")
                .args(["-m", "uvicorn", "app.main:app",
                       "--host", "127.0.0.1", "--port", "8000"])
                .current_dir(app.path().resource_dir()?.join("backend"))
                .spawn()
                .expect("Failed to start backend");

            // Store handle for cleanup
            app.manage(backend);

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running Deck-Me");
}
```

---

## 8) Design Tokens

### Color Palette (`tailwind.config.ts`)
```typescript
const colors = {
  // Background
  'bg-primary': { light: '#FFFFFF', dark: '#0F0F12' },
  'bg-secondary': { light: '#F7F7F5', dark: '#1A1A22' },
  'bg-tertiary': { light: '#EDEDEB', dark: '#25252E' },

  // Text
  'text-primary': { light: '#37352F', dark: '#EAEAEA' },
  'text-secondary': { light: '#787774', dark: '#9B9B9B' },
  'text-muted': { light: '#B4B4B0', dark: '#5A5A65' },

  // Accent
  'accent': { light: '#2F81F7', dark: '#5B9CF7' },
  'accent-hover': { light: '#1A6FE8', dark: '#7BB3FF' },

  // Semantic
  'success': '#22C55E',
  'warning': '#F59E0B',
  'error': '#EF4444',

  // Border
  'border': { light: '#E3E3E0', dark: '#2E2E38' },
};
```

### Spacing
- Grid unit: 4px
- Component padding: 12px / 16px / 24px
- Sidebar width: 220px
- Content max-width: 900px

### Transitions
```css
--transition-fast: 150ms ease-in-out;
--transition-default: 200ms ease-in-out;
--transition-slow: 300ms ease-in-out;
```

---

## 9) Keyboard Shortcuts

| Shortcut      | Action                    | Where          |
|---------------|---------------------------|----------------|
| ⌘K            | Open command palette       | Global         |
| ⌘N            | New research              | Global         |
| ⌘,            | Open settings             | Global         |
| ⌘Enter        | Submit form               | Research view  |
| ⌘P            | Toggle presentation mode  | Preview view   |
| ⌘E            | Export current deck       | Preview/Planner|
| Esc           | Close dialog/modal        | Global         |
| ⌘Z            | Undo (planner edits)      | Planner view   |
| ⌘⇧Z           | Redo (planner edits)      | Planner view   |

---

## 10) Error States (UI Patterns)

| Scenario                         | UI Pattern                              |
|----------------------------------|-----------------------------------------|
| Backend not running              | Full-screen error + "Start Backend" hint|
| Research in progress             | Progress bar + stage indicator          |
| Research failed (recoverable)    | Error card + Retry button               |
| Research failed (non-recoverable)| Error card + "Try different topic" hint |
| No API key configured            | Settings redirect + inline setup        |
| Empty deck list                  | Illustrated empty state + CTA           |
| Media load failure               | Placeholder image + warning badge       |
| WebSocket disconnected           | Reconnecting indicator in status bar    |
