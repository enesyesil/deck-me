# Data Model Contracts — Canonical Schemas (Source of Truth)

## Purpose
These are the **canonical data models** used across the entire system:
- research generation (multi-provider)
- normalization
- slide planning
- rendering
- exporting
- storage

**Hard rule:** Provider-specific objects MUST NOT appear outside provider adapters.  
Everything downstream consumes ONLY these canonical models.

If you change any field here:
1) Update `shared/contracts/*.json` (JSON Schema)
2) Regenerate TS/Python types in `shared/contracts/`
3) Update `docs/API.md`
4) Apply storage migration if needed

---

## 0) ID & Time Conventions (Hard Rules)

### IDs (ULID-based, sortable)
Prefixes:
- ResearchSnapshot: `rs_<ulid>`
- ResearchRun: `rr_<ulid>`
- Deck: `dk_<ulid>`
- SlidePlan: `sp_<ulid>`
- Slide: `sl_<ulid>`
- MediaAsset: `ma_<ulid>`
- Citation: `c_<ulid>`
- VisualSlot: `vs_<ulid>`

### Time
- ISO 8601 UTC timestamps: `2026-02-10T20:15:00Z`

### Paths
- All filesystem paths stored in models are **relative** to configured `DATA_DIR`
- Never store absolute user paths inside models

---

## 1) ResearchRunRequest (Frontend → Backend)
What the user wants researched. Must be structured because deep research models won’t clarify by default.

**Schema:**
- `title?`: string
- `topic`: string (required)
- `audience`: `undergrad | general | expert`
- `tone`: `academic_storytelling | neutral | concise`
- `scope`:
  - `timeRange`: string
  - `geography`: string
  - `mustCover`: string[]
  - `excludedTopics`: string[]
- `outputPrefs`:
  - `visualDensity`: `high | med | low` (default: high)
  - `textDensity`: `low | med | high` (default: low)
  - `includeCitations`: boolean (default: true)
  - `includeVisualQueries`: boolean (default: true)
  - `maxSections`: number (default: 20)
  - `maxWordsPerSectionSummary`: number (default: 80)
- `provider`:
  - `id`: `openai | anthropic | google` (default: openai)
  - `model`: string
  - `budget?`:
    - `maxSeconds`: number (default: 600)
    - `maxOutputTokens`: number (default: 8000)
    - `maxToolCalls`: number (default: 60)

**Validation rules:**
- `topic` required, min length 5
- If `provider.model` missing -> backend sets default per provider

---

## 2) ResearchRun (Backend runtime job record)
Represents an in-progress or completed research job.

**Schema:**
- `id`: `rr_<ulid>`
- `createdAt`: ISO8601
- `status`: `queued | running | done | error | cancelled`
- `request`: ResearchRunRequest
- `provider`:
  - `id`: `openai | anthropic | google`
  - `model`: string
- `progress`:
  - `stage`: `starting | searching | synthesizing | formatting | finalizing`
  - `percent`: number (0–100)
  - `message`: string
- `result?`:
  - `snapshotId`: `rs_<ulid>`
- `error?`:
  - `code`: string
  - `message`: string
  - `recoverable`: boolean
- `metrics?`:
  - `durationMs`: number
  - `inputTokens`: number
  - `outputTokens`: number
  - `estimatedCostUsd`: number

**Notes:**
- Gemini may be fully async; this supports polling.
- Metrics can be partial depending on provider.

---

## 3) Citation
Used in ResearchSnapshot and SlidePlan for traceability.

**Schema:**
- `id`: `c_<ulid>`
- `url`: string
- `title`: string
- `publisher`: string
- `author?`: string
- `publishedAt?`: ISO8601
- `accessedAt`: ISO8601
- `snippet?`: string (<= 240 chars)

**Rules:**
- Always set `accessedAt`
- Prefer reliable publishers (enforced by prompts, not code)

---

## 4) VisualSuggestion
A provider-agnostic request for visuals. Resolved later by Wikimedia fetcher.

**Schema:**
- `type`: `map | image | timeline | chart`
- `query`: string
- `preferredSource`: `wikimedia`
- `whyThisVisual`: string (<= 120 chars)
- `placementHint`: `hero | support | background`

---

## 5) ResearchClaim
Fact statement with citation linkage.

**Schema:**
- `text`: string
- `citationIds`: `c_<ulid>[]`
- `confidence`: `high | med | low`

---

## 6) ResearchSection
Structured research sections for slide planning.

**Schema:**
- `heading`: string
- `summaryBullets`: string[] (3–8)
- `keyDates`: string[]
- `claims`: ResearchClaim[]
- `visualSuggestions`: VisualSuggestion[]

**Constraints:**
- Each bullet ideally <= 160 chars
- If `includeVisualQueries=true`, each section MUST have >= 1 visualSuggestion

---

## 7) ResearchSnapshot (Canonical research artifact)
This is the output of research normalization and the input to slide planning.

**Schema:**
- `id`: `rs_<ulid>`
- `title`: string
- `createdAt`: ISO8601
- `provider`:
  - `id`: `openai | anthropic | google`
  - `model`: string
  - `version?`: string
- `request`: ResearchRunRequest
- `reportMarkdown`: string (human narrative)
- `sections`: ResearchSection[] (must exist; best-effort)
- `citations`: Citation[] (may be empty but must exist)
- `warnings`: string[]
- `rawTracePath?`: string (relative path)

**Invariants:**
- Always produce sections (even if parsed from markdown)
- Never crash on malformed provider output: return warnings instead

---

## 8) DeckCreateRequest (ResearchSnapshot → SlidePlan)
Frontend triggers deck generation.

**Schema:**
- `researchSnapshotId`: `rs_<ulid>`
- `themeId`: string (default: `minimal-classic`)
- `options`:
  - `maxSlides`: number (default: 20)
  - `maxWordsPerSlide`: number (default: 45)
  - `preferMaps`: boolean (default: true)
  - `includeTimelineSlides`: boolean (default: true)
  - `includeCitationsSlide`: boolean (default: true)
  - `speakerNotes`: boolean (default: false)

---

## 9) SlidePlan (Canonical deck planning output)
SlidePlan drives rendering/export. Provider-agnostic.

**Schema:**
- `id`: `sp_<ulid>`
- `createdAt`: ISO8601
- `researchSnapshotId`: `rs_<ulid>`
- `themeId`: string
- `constraints`:
  - `maxSlides`: number
  - `maxWordsPerSlide`: number
  - `minVisualsPerSection`: number (default: 1)
  - `visualDensity`: `high | med | low`
- `slides`: Slide[]

### 9.1 Slide
**Schema:**
- `id`: `sl_<ulid>`
- `type`: `title | content | timeline | map | bibliography`
- `layout`:  
  `title+hero | twoColImageRight | twoColImageLeft | fullBleedImage | timelineVertical | bibliographyList`
- `title`: string
- `bullets`: string[]
- `narrative?`: string (<= 350 chars; optional)
- `visualSlots`: VisualSlot[]
- `citationIds`: `c_<ulid>[]`
- `speakerNotes?`: string

### 9.2 VisualSlot
A place in a slide where an image/map goes.

**Schema:**
- `slotId`: `vs_<ulid>`
- `role`: `hero | support | background`
- `suggestion`: VisualSuggestion
- `resolvedAssetId?`: `ma_<ulid>`

**Rules:**
- If `visualDensity=high`, each content slide should target >= 1 visualSlot.

---

## 10) MediaAsset (Resolved visual)
Represents a downloaded image/map plus license metadata.

**Schema:**
- `id`: `ma_<ulid>`
- `sourceName`: `Wikimedia Commons`
- `originalUrl`: string
- `pageUrl`: string
- `localPath`: string (relative)
- `mimeType`: string
- `width`: number
- `height`: number
- `license`:
  - `name`: string (e.g., CC BY-SA 4.0)
  - `url`: string
  - `requiresAttribution`: boolean
- `attributionText`: string
- `title`: string
- `author?`: string
- `retrievedAt`: ISO8601

**Rules:**
- If `requiresAttribution=true`, we MUST surface attribution in deck exports.

---

## 11) DeckArtifact (Rendered outputs)
A deck instance as generated and saved.

**Schema:**
- `id`: `dk_<ulid>`
- `createdAt`: ISO8601
- `slidePlanId`: `sp_<ulid>`
- `researchSnapshotId`: `rs_<ulid>`
- `status`: `generated | exporting | error`
- `previewHtmlPath`: string (relative)
- `exportedPdfPath?`: string (relative)
- `exportedPptxPath?`: string (relative, optional later)
- `mediaAssets`: MediaAsset[]
- `warnings`: string[]
- `error?`: { code, message }

**Invariants:**
- `previewHtmlPath` must exist for any generated deck
- Export paths can be missing if export not run yet

---

## 12) API Responses (Minimal)
Backend endpoints should return consistent envelopes.

### Standard envelope
- `ok`: boolean
- `data?`: any
- `error?`: { code, message }
- `warnings?`: string[]

Example:
```json
{ "ok": true, "data": { "id": "rs_..." }, "warnings": [] }
```
## 13) Storage Mapping (Summary)

### SQLite tables (minimum)
- `research_runs`
- `research_snapshots`
- `citations`
- `decks`
- `slide_plans`
- `media_assets`

### Filesystem
- `data/research/<rs_id>/report.md`
- `data/research/<rs_id>/snapshot.json`
- `data/decks/<dk_id>/preview.html`
- `data/decks/<dk_id>/export.pdf`
- `data/media/<ma_id>.<ext>`

---

## 14) Change Control

Any change to:
- `ResearchSnapshot` schema
- `SlidePlan` schema
- `MediaAsset` licensing fields

requires:
1) Updating JSON schemas in `shared/contracts/`
2) Regenerating both TS and Python generated types
3) Updating relevant API docs and tests
