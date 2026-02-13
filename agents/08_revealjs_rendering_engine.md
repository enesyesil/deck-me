# 08 — Reveal.js Rendering Engine

> Implementation guide for converting a SlidePlan into a self-contained Reveal.js HTML file.  
> The renderer uses Jinja2 templates and produces a single HTML file with embedded CSS/JS.

---

## 1) Architecture

```
SlidePlan + Theme
       │
       ▼
┌──────────────────┐
│ RevealRenderer    │   Jinja2 templates per slide type
│                   │   Embeds theme CSS, media references
└──────────────────┘
       │
       ▼
   preview.html        Self-contained HTML file (Reveal.js 5.x)
   (saved to data/decks/<dk_id>/preview.html)
```

---

## 2) Renderer Implementation (`app/renderer/reveal_renderer.py`)

```python
"""Reveal.js HTML renderer — SlidePlan → self-contained HTML."""

import structlog
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
from app.models.deck import SlidePlan, Slide
from app.utils.paths import deck_dir
from app.config import get_settings

logger = structlog.get_logger()

TEMPLATES_DIR = Path(__file__).parent / "templates"


class RevealRenderer:
    """Renders a SlidePlan to a Reveal.js HTML file."""

    def __init__(self):
        self._env = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=select_autoescape(["html"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    async def render(self, plan: SlidePlan, theme: dict) -> Path:
        """
        Render a SlidePlan to an HTML file.

        Args:
            plan: The slide plan with all slides
            theme: Theme configuration dict (from shared/themes/*.json)

        Returns:
            Path to the generated HTML file
        """
        # Render each slide to HTML fragment
        slide_fragments = []
        for i, slide in enumerate(plan.slides):
            slide.order = i
            fragment = self._render_slide(slide, theme)
            slide_fragments.append(fragment)

        # Render the full HTML document
        base_template = self._env.get_template("base.html")
        html = base_template.render(
            title=plan.slides[0].title if plan.slides else "Untitled Deck",
            slides=slide_fragments,
            theme=theme,
            reveal_config=theme.get("reveal", {}),
        )

        # Save to filesystem
        output_dir = deck_dir(plan.id)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "preview.html"
        output_path.write_text(html, encoding="utf-8")

        logger.info("deck_rendered", plan_id=plan.id, slides=len(plan.slides), path=str(output_path))
        return output_path

    def _render_slide(self, slide: Slide, theme: dict) -> str:
        """Render a single slide using its type-specific template."""
        template_map = {
            "title": "slide_title.html",
            "content": "slide_content.html",
            "two_column": "slide_two_col.html",
            "media": "slide_media.html",
            "timeline": "slide_timeline.html",
            "bibliography": "slide_bibliography.html",
        }
        template_name = template_map.get(slide.type, "slide_content.html")
        template = self._env.get_template(template_name)
        return template.render(slide=slide, theme=theme)
```

---

## 3) HTML Templates

### `templates/base.html`
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>

    <!-- Reveal.js CSS -->
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/reveal.js@5.1.0/dist/reveal.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/reveal.js@5.1.0/dist/theme/white.css">

    <style>
        /* ─── Theme Overrides ─── */
        :root {
            --r-background-color: {{ theme.colors.background }};
            --r-main-color: {{ theme.colors.text }};
            --r-heading-color: {{ theme.colors.heading }};
            --r-link-color: {{ theme.colors.accent }};
        }

        .reveal {
            font-family: {{ theme.fonts.body.family }};
            font-weight: {{ theme.fonts.body.weight }};
            line-height: {{ theme.fonts.body.lineHeight }};
        }

        .reveal h1, .reveal h2, .reveal h3 {
            font-family: {{ theme.fonts.heading.family }};
            font-weight: {{ theme.fonts.heading.weight }};
            text-transform: {{ theme.fonts.heading.transform }};
            color: {{ theme.colors.heading }};
        }

        .reveal ul li {
            margin-bottom: 0.5em;
        }

        .reveal .slide-content ul li::marker {
            color: {{ theme.colors.accent }};
        }

        /* ─── Slide Type Styles ─── */
        .slide-title {
            background: {{ theme.slides.titleSlide.backgroundColor }};
            color: {{ theme.slides.titleSlide.textColor }};
        }

        .slide-title h1 {
            color: {{ theme.slides.titleSlide.textColor }};
            font-size: 2.5em;
        }

        .slide-media img {
            max-width: {{ theme.slides.mediaSlide.imageMaxWidth }};
            border-radius: {{ theme.slides.mediaSlide.imageCornerRadius }};
        }

        .slide-bibliography {
            font-size: {{ theme.slides.bibliographySlide.fontSize }};
            text-align: left;
        }

        .attribution {
            position: absolute;
            bottom: 1em;
            right: 1em;
            font-size: 0.5em;
            opacity: 0.6;
        }

        .speaker-notes-visible .attribution {
            opacity: 1;
        }
    </style>
</head>
<body>
    <div class="reveal">
        <div class="slides">
            {% for slide_html in slides %}
            {{ slide_html }}
            {% endfor %}
        </div>
    </div>

    <!-- Reveal.js -->
    <script src="https://cdn.jsdelivr.net/npm/reveal.js@5.1.0/dist/reveal.js"></script>
    <script>
        Reveal.initialize({
            width: {{ reveal_config.get('width', 1920) }},
            height: {{ reveal_config.get('height', 1080) }},
            margin: {{ reveal_config.get('margin', 0.04) }},
            center: {{ 'true' if reveal_config.get('center', true) else 'false' }},
            hash: {{ 'true' if reveal_config.get('hash', true) else 'false' }},
            progress: {{ 'true' if reveal_config.get('progress', true) else 'false' }},
            controls: {{ 'true' if reveal_config.get('controls', true) else 'false' }},
            transition: '{{ theme.transitions.slide }}',
            transitionSpeed: '{{ theme.transitions.speed }}',
        });
    </script>
</body>
</html>
```

### `templates/slide_title.html`
```html
<section class="slide-title" data-slide-index="{{ slide.order }}">
    <h1>{{ slide.title }}</h1>
    {% if slide.bullets %}
    <p class="subtitle">{{ slide.bullets[0] }}</p>
    {% endif %}
    <aside class="notes">{{ slide.speaker_notes }}</aside>
</section>
```

### `templates/slide_content.html`
```html
<section class="slide-content" data-slide-index="{{ slide.order }}">
    <h2>{{ slide.title }}</h2>
    <ul>
        {% for bullet in slide.bullets %}
        <li>{{ bullet }}</li>
        {% endfor %}
    </ul>
    <aside class="notes">{{ slide.speaker_notes }}</aside>
</section>
```

### `templates/slide_two_col.html`
```html
<section class="slide-two-col" data-slide-index="{{ slide.order }}">
    <h2>{{ slide.title }}</h2>
    <div style="display: flex; gap: 2em;">
        <div style="flex: 1;">
            <ul>
                {% for bullet in slide.bullets[:len(slide.bullets)//2] %}
                <li>{{ bullet }}</li>
                {% endfor %}
            </ul>
        </div>
        <div style="flex: 1;">
            <ul>
                {% for bullet in slide.bullets[len(slide.bullets)//2:] %}
                <li>{{ bullet }}</li>
                {% endfor %}
            </ul>
        </div>
    </div>
    <aside class="notes">{{ slide.speaker_notes }}</aside>
</section>
```

### `templates/slide_media.html`
```html
<section class="slide-media" data-slide-index="{{ slide.order }}">
    <h2>{{ slide.title }}</h2>
    {% if slide.visual_slots %}
    <div class="media-container">
        {% for slot in slide.visual_slots %}
        {% if slot.resolved_local_path %}
        <img src="{{ slot.resolved_local_path }}" alt="{{ slot.query }}">
        <div class="attribution">{{ slot.get('attribution', '') }}</div>
        {% endif %}
        {% endfor %}
    </div>
    {% endif %}
    {% if slide.bullets %}
    <ul>
        {% for bullet in slide.bullets %}
        <li>{{ bullet }}</li>
        {% endfor %}
    </ul>
    {% endif %}
    <aside class="notes">{{ slide.speaker_notes }}</aside>
</section>
```

### `templates/slide_timeline.html`
```html
<section class="slide-timeline" data-slide-index="{{ slide.order }}">
    <h2>{{ slide.title }}</h2>
    <div class="timeline">
        {% for bullet in slide.bullets %}
        <div class="timeline-item">
            <div class="timeline-marker"></div>
            <div class="timeline-content">{{ bullet }}</div>
        </div>
        {% endfor %}
    </div>
    <aside class="notes">{{ slide.speaker_notes }}</aside>
</section>
```

### `templates/slide_bibliography.html`
```html
<section class="slide-bibliography" data-slide-index="{{ slide.order }}">
    <h2>{{ slide.title }}</h2>
    <div class="bibliography-list" style="column-count: {{ theme.slides.bibliographySlide.columns }};">
        <ol>
            {% for source in slide.bullets %}
            <li>{{ source }}</li>
            {% endfor %}
        </ol>
    </div>
    <aside class="notes">{{ slide.speaker_notes }}</aside>
</section>
```

---

## 4) Testing the Renderer

```python
# tests/unit/test_renderer.py
import pytest
from app.renderer.reveal_renderer import RevealRenderer
from app.models.deck import SlidePlan, Slide

@pytest.fixture
def renderer():
    return RevealRenderer()

@pytest.fixture
def sample_plan():
    return SlidePlan(
        snapshot_id="rs_test",
        slides=[
            Slide(type="title", title="Test Deck", bullets=["Subtitle"]),
            Slide(type="content", title="Section 1", bullets=["Point 1", "Point 2"]),
        ],
    )

@pytest.fixture
def sample_theme():
    return {
        "colors": {"background": "#FFF", "text": "#333", "heading": "#000", "accent": "#2F81F7"},
        "fonts": {
            "heading": {"family": "Georgia, serif", "weight": 700, "transform": "none"},
            "body": {"family": "Inter, sans-serif", "weight": 400, "lineHeight": 1.6},
        },
        "slides": {
            "titleSlide": {"backgroundColor": "#1A1A2E", "textColor": "#FFF"},
            "contentSlide": {"bulletStyle": "disc", "bulletColor": "#2F81F7"},
            "mediaSlide": {"imageMaxWidth": "70%", "imageCornerRadius": "8px"},
            "bibliographySlide": {"fontSize": "0.7em", "columns": 2},
        },
        "transitions": {"slide": "slide", "speed": "default"},
        "reveal": {"width": 1920, "height": 1080},
    }

@pytest.mark.asyncio
async def test_render_creates_html_file(renderer, sample_plan, sample_theme, tmp_path):
    # Override data dir for test
    path = await renderer.render(sample_plan, sample_theme)
    assert path.exists()
    html = path.read_text()
    assert "reveal.js" in html
    assert "Test Deck" in html
```
