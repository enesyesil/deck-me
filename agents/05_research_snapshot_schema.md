# 05 — Research Snapshot Schema

> Canonical schema reference for ResearchSnapshot, the primary output of research normalization.  
> This file exists as a quick reference — the full canonical definitions are in `agents/00_data_model_contracts.md`.

---

## 1) Why This Schema Exists

Every LLM provider returns different output formats:
- OpenAI: JSON via `response_format: json_object`
- Claude: May return XML-tagged sections or prose
- Gemini: May return structured or freeform markdown

The **normalizer** converts any of these into a single canonical **ResearchSnapshot**, which is the ONLY format consumed by downstream components (planner, renderer, storage).

---

## 2) Complete Schema (Python Pydantic v2)

File: `apps/backend/app/models/research.py`

```python
"""Canonical research models — Pydantic v2."""

from datetime import datetime, timezone
from pydantic import BaseModel, Field, field_validator
from app.utils.ids import generate_id


# ─── Sub-models ──────────────────────────────────────

class Citation(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("citation"))
    url: str
    title: str
    publisher: str
    author: str | None = None
    published_at: datetime | None = None
    accessed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    snippet: str | None = Field(None, max_length=240)


class VisualSuggestion(BaseModel):
    type: str = Field(..., pattern=r"^(map|image|timeline|chart)$")
    query: str = Field(..., min_length=3)
    preferred_source: str = "wikimedia"
    why_this_visual: str = Field(..., max_length=120)
    placement_hint: str = Field("support", pattern=r"^(hero|support|background)$")


class ResearchClaim(BaseModel):
    text: str = Field(..., min_length=10)
    citation_ids: list[str] = []         # references Citation.id or index
    confidence: str = Field("med", pattern=r"^(high|med|low)$")


class ResearchSection(BaseModel):
    heading: str = Field(..., min_length=3)
    summary_bullets: list[str] = Field(..., min_length=3, max_length=8)
    key_dates: list[str] = []
    claims: list[ResearchClaim] = []
    visual_suggestions: list[VisualSuggestion] = []

    @field_validator("summary_bullets")
    @classmethod
    def validate_bullets(cls, v):
        for bullet in v:
            if len(bullet) > 160:
                # Truncate rather than reject
                pass  # normalizer handles truncation
        return v


class ProviderInfo(BaseModel):
    id: str                              # openai | anthropic | google
    model: str                           # gpt-4o, claude-sonnet-4-20250514, etc.
    version: str | None = None


# ─── Main Model ──────────────────────────────────────

class ResearchSnapshot(BaseModel):
    """Canonical, provider-agnostic research output."""
    id: str = Field(default_factory=lambda: generate_id("research_snapshot"))
    title: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    provider: ProviderInfo
    request: dict                        # original ResearchRunRequest as dict
    report_markdown: str = ""            # human-readable narrative
    sections: list[ResearchSection]      # structured sections (≥1 required)
    citations: list[Citation] = []       # may be empty but must exist
    warnings: list[str] = []             # normalizer warnings
    raw_trace_path: str | None = None    # relative path to raw LLM response

    @field_validator("sections")
    @classmethod
    def require_sections(cls, v):
        if len(v) == 0:
            raise ValueError("ResearchSnapshot must have at least 1 section")
        return v


# ─── Request Model ───────────────────────────────────

class ResearchRunRequest(BaseModel):
    """Frontend → Backend research request."""
    topic: str = Field(..., min_length=5)
    title: str | None = None
    audience: str = "general"            # undergrad | general | expert
    tone: str = "neutral"                # academic_storytelling | neutral | concise
    scope: dict = Field(default_factory=dict)
    outputPrefs: dict = Field(default_factory=lambda: {
        "visualDensity": "high",
        "textDensity": "low",
        "includeCitations": True,
        "includeVisualQueries": True,
        "maxSections": 20,
        "maxWordsPerSectionSummary": 80,
    })
    provider: dict = Field(default_factory=lambda: {"id": "openai"})


class ResearchRun(BaseModel):
    """Backend runtime record of a research job."""
    id: str = Field(default_factory=lambda: generate_id("research_run"))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "queued"               # queued | running | done | error | cancelled
    request: ResearchRunRequest
    provider: ProviderInfo | None = None
    progress: dict = Field(default_factory=lambda: {
        "stage": "starting",
        "percent": 0,
        "message": "",
    })
    result: dict | None = None           # {"snapshotId": "rs_xxx"}
    error: dict | None = None            # {"code": "...", "message": "...", "recoverable": True}
    metrics: dict | None = None          # duration, tokens, cost
```

---

## 3) Validation Rules (Binding)

| Field                          | Rule                                          |
|--------------------------------|-----------------------------------------------|
| `topic`                        | Required, min 5 characters                    |
| `sections`                     | At least 1 section required                   |
| `sections[].summary_bullets`   | 3–8 bullets per section                       |
| `sections[].summary_bullets[]` | Max 160 characters per bullet                 |
| `citations[].snippet`          | Max 240 characters                            |
| `visual_suggestions[].query`   | Min 3 characters                              |
| `visual_suggestions[].why`     | Max 120 characters                            |
| `summary` (in JSON output)     | Max 500 characters                            |
| `claims[].confidence`          | Must be "high", "med", or "low"               |
| `visual_suggestions[].type`    | Must be "map", "image", "timeline", or "chart"|

---

## 4) Serialization

### To JSON (for API responses and file storage)
```python
snapshot = ResearchSnapshot(...)
json_str = snapshot.model_dump_json(indent=2)

# Save to filesystem
path = research_dir(snapshot.id) / "snapshot.json"
path.write_text(json_str)
```

### From JSON (loading from files)
```python
json_str = path.read_text()
snapshot = ResearchSnapshot.model_validate_json(json_str)
```

### To Database (ORM row)
```python
row = ResearchSnapshotRow(
    id=snapshot.id,
    title=snapshot.title,
    provider_id=snapshot.provider.id,
    model=snapshot.provider.model,
    sections_json=[s.model_dump() for s in snapshot.sections],
    citations_json=[c.model_dump() for c in snapshot.citations],
    request_json=snapshot.request,
    warnings=snapshot.warnings,
)
```
