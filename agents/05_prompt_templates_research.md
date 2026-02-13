# 05 — Prompt Templates: Research

> All prompt templates used for LLM research calls.  
> Templates live in `apps/backend/prompts/` as plain text files loaded at startup.

---

## 1) File Layout

```
apps/backend/prompts/
├── research_system.txt          # system prompt for research
├── research_user.txt            # user prompt template (Jinja2-style)
├── planner_system.txt           # system prompt for slide planning (see agent 06)
└── planner_user.txt             # user prompt template for planning (see agent 06)
```

---

## 2) Research System Prompt (`research_system.txt`)

```text
You are an expert research analyst creating structured research reports for
academic-quality presentation slides.

Your task: Given a topic and parameters, produce a thorough, factual research
report as a single valid JSON object.

═══════════════════════════════════════════════════════════════
OUTPUT FORMAT (strict JSON — no markdown wrapping, no commentary)
═══════════════════════════════════════════════════════════════

{
  "title": "<Research title — concise, descriptive>",
  "summary": "<2-3 sentence overview, max 500 characters>",
  "sections": [
    {
      "heading": "<Section title>",
      "summaryBullets": [
        "<Bullet point, max 160 chars each, 3-8 bullets per section>"
      ],
      "keyDates": ["<YYYY: Event description>"],
      "claims": [
        {
          "text": "<Factual claim statement>",
          "citationIds": [0, 1],
          "confidence": "high | med | low"
        }
      ],
      "visualSuggestions": [
        {
          "type": "image | map | timeline | chart",
          "query": "<Wikimedia Commons search query>",
          "preferredSource": "wikimedia",
          "whyThisVisual": "<Why this visual helps, max 120 chars>",
          "placementHint": "hero | support | background"
        }
      ]
    }
  ],
  "citations": [
    {
      "url": "<Full URL or empty string>",
      "title": "<Source title>",
      "publisher": "<Publisher or organization>",
      "author": "<Author if known, else omit>",
      "snippet": "<Brief relevant quote, max 240 chars>"
    }
  ]
}

═══════════════════════════════════════════════════════════════
RULES
═══════════════════════════════════════════════════════════════

1. FACTUAL: Distinguish verified facts from interpretations. Use "confidence":
   "high" only for well-established, broadly accepted facts.

2. CITATIONS: Reference real, verifiable sources. Never fabricate URLs. If
   unsure of a URL, set url to empty string "". Always include title & publisher.

3. BULLETS: Each bullet ≤ 160 characters. 3-8 bullets per section. Use concise,
   slide-ready language.

4. VISUALS: When visual queries are requested, EVERY section MUST have ≥ 1
   visualSuggestion. Write Wikimedia Commons search queries that would find
   relevant, high-quality images (e.g., "Berlin Wall 1989 photograph" not
   "Berlin Wall").

5. STRUCTURE: Order sections by logical narrative flow, not alphabetically.
   Open with context/background, build to key insights, close with impact or
   future outlook.

6. JSON ONLY: Your entire response must be a single valid JSON object.
   No markdown code fences. No explanatory text outside the JSON. No trailing
   commas.
```

---

## 3) Research User Prompt Template (`research_user.txt`)

```text
Research the following topic: "{{ topic }}"

───────────────────────────────
TARGET AUDIENCE: {{ audience }}
TONE: {{ tone }}
───────────────────────────────

{% if scope.timeRange %}
TIME RANGE: {{ scope.timeRange }}
{% endif %}
{% if scope.geography %}
GEOGRAPHY: {{ scope.geography }}
{% endif %}
{% if scope.mustCover %}
MUST COVER: {{ scope.mustCover | join(', ') }}
{% endif %}
{% if scope.excludedTopics %}
EXCLUDE: {{ scope.excludedTopics | join(', ') }}
{% endif %}

───────────────────────────────
OUTPUT PREFERENCES:
- Maximum sections: {{ maxSections }}
- Max words per section summary: {{ maxWordsPerSectionSummary }}
{% if includeCitations %}
- Include citations with URLs where available
{% endif %}
{% if includeVisualQueries %}
- Include visual media suggestions for each section
  (queries should target Wikimedia Commons)
{% endif %}
───────────────────────────────

{% if depth == "quick" %}
Provide a brief, focused overview. Prioritize the most important points.
Keep to {{ maxSections | default(5) }} sections maximum.
{% elif depth == "deep" %}
Provide an exhaustive, deeply researched analysis. Cover nuances, historical
context, multiple perspectives, and cite as many sources as possible.
Include up to {{ maxSections | default(20) }} sections.
{% else %}
Provide a balanced, thorough report suitable for a professional presentation.
{% endif %}
```

---

## 4) Loading Templates at Runtime

```python
# apps/backend/app/providers/prompt_loader.py

from pathlib import Path
from jinja2 import Template

PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"

_cache: dict[str, str] = {}


def load_prompt(filename: str) -> str:
    """Load a prompt template file. Cached after first read."""
    if filename not in _cache:
        path = PROMPTS_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Prompt template not found: {path}")
        _cache[filename] = path.read_text()
    return _cache[filename]


def render_research_prompt(
    topic: str,
    audience: str = "general",
    tone: str = "neutral",
    scope: dict = None,
    depth: str = "standard",
    max_sections: int = 8,
    max_words: int = 80,
    include_citations: bool = True,
    include_visuals: bool = True,
) -> tuple[str, str]:
    """
    Render system and user prompts for a research call.

    Returns:
        (system_prompt, user_prompt) tuple
    """
    system = load_prompt("research_system.txt")

    template = Template(load_prompt("research_user.txt"))
    user = template.render(
        topic=topic,
        audience=audience,
        tone=tone,
        scope=scope or {},
        depth=depth,
        maxSections=max_sections,
        maxWordsPerSectionSummary=max_words,
        includeCitations=include_citations,
        includeVisualQueries=include_visuals,
    )

    return system, user
```

---

## 5) Prompt Design Principles

| Principle                      | Why                                          |
|--------------------------------|----------------------------------------------|
| JSON-only output               | Reliable parsing, no regex needed            |
| Character limits in prompt     | Prevents LLM from generating unusable content|
| Explicit section count         | Controls output length and token usage       |
| Visual query guidance          | Ensures Wikimedia-friendly search terms      |
| Citation format in prompt      | Standardizes source format                   |
| Depth modifiers                | Same prompt structure, different instructions|
| No markdown fences instruction | Common LLM habit that breaks JSON parsing    |

---

## 6) Testing Prompts

```python
# tests/unit/test_prompt_templates.py

def test_research_prompt_renders():
    system, user = render_research_prompt(
        topic="Climate Change",
        audience="expert",
        tone="academic_storytelling",
        scope={"timeRange": "2000-2025", "mustCover": ["sea level rise", "carbon emissions"]},
        depth="deep",
    )
    assert "Climate Change" in user
    assert "expert" in user
    assert "sea level rise" in user
    assert "exhaustive" in user  # deep mode instruction
    assert "JSON" in system

def test_quick_depth_limits_sections():
    _, user = render_research_prompt(topic="AI", depth="quick", max_sections=5)
    assert "5" in user
    assert "brief" in user
```
