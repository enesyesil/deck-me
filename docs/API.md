# API Reference

**Base URL**: `http://localhost:8000/api/v1`

## Endpoints

### Research

#### POST /research
Start research on a topic.
```json
// Request
{ "topic": "string", "provider": "openai", "depth": "standard" }

// Response 202
{ "id": "uuid", "status": "processing" }
```

#### GET /research/:id
Get research status and results.
```json
// Response 200
{ "id": "uuid", "status": "completed", "snapshot": { ... } }
```

### Decks

#### POST /decks
Create a deck from research.
```json
// Request
{ "research_snapshot_id": "uuid", "theme": "modern-dark", "slide_count": 10 }

// Response 201
{ "id": "uuid", "status": "planning" }
```

#### GET /decks/:id
Get deck details including slide plan.

#### POST /decks/:id/render
Trigger HTML rendering of a deck.

#### POST /decks/:id/export
Export deck to PDF.
```json
// Request
{ "format": "pdf", "include_notes": false }

// Response 202
{ "id": "uuid", "download_url": "/api/v1/exports/{id}/download" }
```

### Media

#### GET /media/search?q={query}&limit=5
Search Wikimedia Commons for media.

### System

#### GET /health
Health check endpoint.
```json
// Response 200
{ "status": "ok", "version": "1.0.0" }
```

## WebSocket

### WS /ws/progress
Real-time progress updates.
```json
{ "type": "research_progress", "id": "uuid", "progress": 0.75, "message": "..." }
```

## Errors
```json
{ "error": { "code": "PROVIDER_ERROR", "message": "...", "details": {} } }
```
