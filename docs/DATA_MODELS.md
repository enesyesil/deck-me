# Data Models

## Core Entities

### ResearchSnapshot
Normalized research output from any AI provider.

| Field          | Type           | Description                  |
|----------------|----------------|------------------------------|
| id             | UUID           | Unique identifier            |
| topic          | string         | Research topic               |
| provider       | string         | AI provider used             |
| summary        | string         | 2–3 sentence overview        |
| sections       | Section[]      | Research sections            |
| key_facts      | string[]       | Top facts (max 10)           |
| sources        | Source[]       | Referenced sources           |
| created_at     | datetime       | Creation timestamp (UTC)     |
| metadata       | dict           | Provider-specific data       |

### SlidePlan
Visual-first slide plan generated from research.

| Field               | Type        | Description              |
|---------------------|-------------|--------------------------|
| id                  | UUID        | Unique identifier        |
| research_snapshot_id| UUID        | Source research           |
| slides              | SlideSpec[] | Ordered slide specs      |
| theme               | string      | Theme identifier         |
| layout_mode         | string      | Auto/manual layout       |
| created_at          | datetime    | Creation timestamp       |

### SlideSpec
Individual slide specification.

| Field          | Type     | Description                              |
|----------------|----------|------------------------------------------|
| index          | int      | Slide order (0-based)                    |
| title          | string   | Slide title                              |
| body           | string   | Main content                             |
| layout         | string   | Layout type (title/content/two-column/…) |
| media_queries  | string[] | Suggested media search terms             |
| speaker_notes  | string   | Presenter notes                          |

### DeckArtifact
Final rendered deck output.

| Field           | Type        | Description            |
|-----------------|-------------|------------------------|
| id              | UUID        | Unique identifier      |
| slide_plan_id   | UUID        | Source slide plan       |
| html_path       | string      | Path to rendered HTML   |
| pdf_path        | string?     | Path to exported PDF    |
| media_manifest  | MediaRef[]  | Media files used       |
| created_at      | datetime    | Creation timestamp     |
