# 04 — LangChain / LangGraph Integration

> Implementation guide for optional LangChain and LangGraph integration.  
> LangChain is used for prompt management and output parsing.  
> LangGraph is used for multi-step research orchestration.

---

## 1) Role in Architecture

LangChain and LangGraph are **optional** layers:
- Providers CAN use LangChain LLM wrappers — or call SDKs directly
- The planner CAN use LangGraph for multi-step workflows — or use simple sequential logic
- **Critical rule**: LangChain types NEVER appear in canonical models or outside the provider/planner packages

```
┌──────────────────────────────────────────────┐
│             App Core (canonical types)        │
│       ResearchSnapshot, SlidePlan, etc.       │
│                                               │
│  ┌─────────────────────────────────────────┐  │
│  │ Provider Adapters (optional LangChain)  │  │
│  │   OpenAI: can use ChatOpenAI            │  │
│  │   Claude: can use ChatAnthropic         │  │
│  └─────────────────────────────────────────┘  │
│                                               │
│  ┌─────────────────────────────────────────┐  │
│  │ Planner (optional LangGraph)            │  │
│  │   Research → Plan → Refine graph        │  │
│  └─────────────────────────────────────────┘  │
│                                               │
│  BOUNDARY: LangChain types NEVER cross here   │
└──────────────────────────────────────────────┘
```

---

## 2) LangChain Usage: Prompt Templates

File: `apps/backend/app/providers/langchain_prompts.py`

```python
"""LangChain prompt templates for research."""

from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate

research_prompt = ChatPromptTemplate.from_messages([
    SystemMessagePromptTemplate.from_template(
        "You are an expert research analyst creating content for presentation slides.\n"
        "Output structured JSON following the ResearchSnapshot schema.\n"
        "Rules:\n"
        "- Be factual and objective\n"
        "- Each section must have 3-8 bullets under 160 chars\n"
        "- Include visual suggestions if requested\n"
        "- Citations must reference real sources\n"
        "- Output valid JSON only, no markdown"
    ),
    HumanMessagePromptTemplate.from_template(
        'Research topic: "{topic}"\n'
        'Audience: {audience}\n'
        'Tone: {tone}\n'
        'Max sections: {max_sections}\n'
        '{scope_instructions}\n'
        '{visual_instructions}'
    ),
])
```

### Using in a Provider
```python
from langchain_openai import ChatOpenAI
from app.providers.langchain_prompts import research_prompt

llm = ChatOpenAI(model="gpt-4o", temperature=0.4)
chain = research_prompt | llm

result = await chain.ainvoke({
    "topic": request.topic,
    "audience": request.audience or "general",
    "tone": request.tone or "neutral",
    "max_sections": request.outputPrefs.get("maxSections", 8),
    "scope_instructions": "...",
    "visual_instructions": "Include visual suggestions for Wikimedia" if include_visuals else "",
})

raw_json = result.content  # still raw string — normalizer handles parsing
```

---

## 3) LangChain Usage: Output Parsing

```python
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field

class ResearchOutput(BaseModel):
    """Schema for LLM research output parsing."""
    title: str
    summary: str
    sections: list[dict]
    citations: list[dict]

parser = JsonOutputParser(pydantic_object=ResearchOutput)

# Use in chain:
chain = research_prompt | llm | parser
# Returns dict instead of raw string — validated against schema
```

---

## 4) LangGraph Usage: Research Orchestration

File: `apps/backend/app/providers/research_graph.py`

```python
"""LangGraph state machine for multi-step research (optional)."""

from typing import TypedDict
from langgraph.graph import StateGraph, END

class ResearchState(TypedDict):
    topic: str
    request: dict
    raw_output: str
    sections_count: int
    needs_deepening: bool
    snapshot: dict | None
    warnings: list[str]
    iteration: int


def initial_research(state: ResearchState) -> ResearchState:
    """Step 1: Run initial research via provider."""
    # Call provider.research(request)
    # Parse raw output, count sections
    # Decide if sections are sufficient
    return {
        **state,
        "raw_output": "...",
        "sections_count": 5,
        "needs_deepening": False,
        "iteration": state["iteration"] + 1,
    }


def check_depth(state: ResearchState) -> str:
    """Decision node: is research deep enough?"""
    if state["sections_count"] < 3 and state["iteration"] < 3:
        return "deepen"
    return "normalize"


def deepen_research(state: ResearchState) -> ResearchState:
    """Step 2: Ask LLM to expand on thin sections."""
    # Call provider with focused prompt on weak sections
    return {**state, "needs_deepening": False}


def normalize(state: ResearchState) -> ResearchState:
    """Step 3: Normalize raw output to ResearchSnapshot."""
    # Call normalizer
    return {**state, "snapshot": {}}


# ─── Build Graph ──────────────────────────────────────

graph = StateGraph(ResearchState)

graph.add_node("research", initial_research)
graph.add_node("deepen", deepen_research)
graph.add_node("normalize", normalize)

graph.set_entry_point("research")
graph.add_conditional_edges("research", check_depth, {
    "deepen": "deepen",
    "normalize": "normalize",
})
graph.add_edge("deepen", "research")  # loop back
graph.add_edge("normalize", END)

research_workflow = graph.compile()
```

### Execution
```python
result = await research_workflow.ainvoke({
    "topic": "Artificial Intelligence",
    "request": request.model_dump(),
    "raw_output": "",
    "sections_count": 0,
    "needs_deepening": False,
    "snapshot": None,
    "warnings": [],
    "iteration": 0,
})
```

---

## 5) When to Use LangChain vs Direct SDK

| Scenario                                    | Recommendation        |
|---------------------------------------------|-----------------------|
| Simple single-call research                 | Direct SDK            |
| Prompt templating with many variables       | LangChain prompts     |
| Structured output parsing                   | LangChain parser      |
| Multi-step research with branching          | LangGraph             |
| Slide planning with iteration loops         | LangGraph             |
| Media search (Wikimedia API)                | Direct `httpx`        |

---

## 6) Dependencies

```toml
# In pyproject.toml
dependencies = [
    "langchain-core>=0.3",
    "langchain-openai>=0.2",
    # "langchain-anthropic>=0.2",  # when Claude is active
    # "langchain-google-genai>=2.0",  # when Gemini is active
    "langgraph>=0.2",
]
```

---

## 7) Boundary Rules (Critical)

1. **LangChain model objects** (`ChatOpenAI`, `ChatAnthropic`) stay inside `providers/`
2. **LangChain prompt templates** stay inside `providers/` or `app/planner/`
3. **LangGraph state machines** stay inside `providers/` or `app/planner/`
4. **NEVER**: Import LangChain types in `models/`, `routes/`, `services/`, `db/`
5. **NEVER**: Return LangChain `AIMessage` objects from provider methods — only raw strings
6. **NEVER**: Store LangChain types in the database
