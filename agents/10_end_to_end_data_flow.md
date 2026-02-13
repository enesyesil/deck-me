# 10 — End-to-End Data Flow

> Complete trace of a research request from user input to rendered deck.  
> Use this as a reference for debugging and understanding how all components connect.

---

## Flow Diagram

```
USER types topic in TopicForm
         │
         ▼
┌─────────────────────────────────────────────────────────────────────┐
│ FRONTEND                                                           │
│                                                                     │
│ 1. TopicForm.onSubmit() validates input                            │
│ 2. POST /api/v1/research { topic, audience, tone, scope, prefs }   │
│ 3. Receives { id: "rr_xxx", status: "queued" }                    │
│ 4. Opens WebSocket ws://127.0.0.1:8000/ws/progress                │
│ 5. Displays ProgressTracker                                        │
│ 6. On WS message { type: "research_progress", progress: 0.5 }     │
│    → updates progress bar                                          │
│ 7. On WS message { type: "research_progress", progress: 1.0 }     │
│    → GET /api/v1/research/rr_xxx/snapshot                          │
│ 8. Displays ResearchComplete view                                  │
│ 9. User clicks "Plan Slides →"                                    │
│10. POST /api/v1/decks { snapshot_id: "rs_xxx", theme_id, prefs }  │
│11. Receives { id: "dk_xxx", status: "pending" }                   │
│12. Listens for WS { type: "render_progress" }                     │
│13. On complete → navigates to /decks/dk_xxx/preview                │
│14. Loads iframe with preview HTML from backend                     │
│15. User clicks "Export PDF" → POST /api/v1/decks/dk_xxx/export    │
│16. Downloads PDF via GET /exports/dk_xxx/download                  │
└─────────────────────────────────────────────────────────────────────┘
         │ HTTP/WS
         ▼
┌─────────────────────────────────────────────────────────────────────┐
│ BACKEND                                                             │
│                                                                     │
│ POST /api/v1/research                                               │
│  1. Validate ResearchRunRequest (Pydantic)                         │
│  2. Create ResearchRunRow in DB (status: "queued")                 │
│  3. Background task → ResearchService.execute_run(run_id)          │
│  4. Return { id, status } immediately (202-style)                  │
│                                                                     │
│ ResearchService.execute_run():                                      │
│  5. Update run status → "running"                                  │
│  6. Resolve provider (ProviderRegistry)                            │
│  7. Build prompts (render_research_prompt)                         │
│  8. Call provider.research(request) → raw JSON string              │
│  9. WS broadcast: { progress: 0.3, stage: "researching" }         │
│ 10. Normalize: OpenAINormalizer.normalize(raw, request, provider)  │
│ 11. WS broadcast: { progress: 0.7, stage: "normalizing" }         │
│ 12. Save ResearchSnapshot:                                         │
│     a. Write snapshot.json to DATA_DIR/research/rs_xxx/            │
│     b. Write report.md to DATA_DIR/research/rs_xxx/                │
│     c. Write raw_trace.json to DATA_DIR/research/rs_xxx/           │
│     d. Insert ResearchSnapshotRow in DB                            │
│ 13. Update run: status → "done", snapshot_id → rs_xxx             │
│ 14. WS broadcast: { progress: 1.0, stage: "done" }                │
│                                                                     │
│ POST /api/v1/decks                                                  │
│ 15. Validate DeckCreateRequest                                     │
│ 16. Load ResearchSnapshot from DB                                  │
│ 17. Background task → DeckService.plan_and_render(deck_id)         │
│                                                                     │
│ DeckService.plan_and_render():                                      │
│ 18. SlidePlanner.plan(snapshot, constraints) → SlidePlan           │
│ 19. WS broadcast: { progress: 0.3, stage: "planning" }            │
│ 20. MediaService.resolve_visual_slots(plan) → download media       │
│ 21. WS broadcast: { progress: 0.6, stage: "media" }               │
│ 22. Load theme from shared/themes/theme_id.json                    │
│ 23. RevealRenderer.render(plan, theme) → preview.html              │
│ 24. Save to DATA_DIR/decks/dk_xxx/preview.html                     │
│ 25. Update deck: status → "generated", preview_html_path           │
│ 26. WS broadcast: { progress: 1.0, stage: "done" }                │
│                                                                     │
│ POST /api/v1/decks/:id/export                                      │
│ 27. PDFExporter.export(deck_id) → Playwright renders HTML to PDF   │
│ 28. Save to DATA_DIR/exports/dk_xxx/deck.pdf                       │
│ 29. Return { path, format }                                        │
└─────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────┐
│ FILES ON DISK (DATA_DIR)                                            │
│                                                                     │
│ data/deck-me.db              ← SQLite database                     │
│ data/research/rs_xxx/        ← snapshot.json, report.md, trace     │
│ data/media/ma_xxx.jpg        ← downloaded Wikimedia images          │
│ data/decks/dk_xxx/preview.html ← rendered Reveal.js deck           │
│ data/exports/dk_xxx/deck.pdf   ← exported PDF                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Timing Expectations

| Step                          | Expected Duration    |
|-------------------------------|----------------------|
| Research call (LLM)           | 10–60 seconds        |
| Normalization                 | < 100 ms             |
| Slide planning (rule-based)   | < 50 ms              |
| Slide planning (LLM-assisted) | 5–15 seconds         |
| Media search (Wikimedia)      | 1–3 seconds per query|
| Media download                | 0.5–5 seconds each   |
| HTML rendering                | < 200 ms             |
| PDF export (Playwright)       | 3–10 seconds         |
| **Total (happy path)**        | **20–90 seconds**    |
