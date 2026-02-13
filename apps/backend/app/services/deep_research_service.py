"""Deep (agentic) research service using a researcher/critic/synthesizer loop."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal

import structlog
from pydantic import BaseModel, Field

from app.db.models import ResearchIterationRow
from app.models.research import (
    Citation,
    Claim,
    ProviderInfo,
    ResearchSection,
    ResearchSnapshot,
    VisualSuggestion,
)
from app.providers.base import ProviderError
from app.utils.ids import generate_id
from app.utils.secrets import get_api_key
from app.ws.progress import progress_manager

if TYPE_CHECKING:
    from app.db.repository import Repository

try:
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI
    from langgraph.graph import END, StateGraph

    _DEEP_LIBS_AVAILABLE = True
except Exception:
    HumanMessage = Any  # type: ignore[misc,assignment]
    SystemMessage = Any  # type: ignore[misc,assignment]
    ChatOpenAI = None  # type: ignore[misc,assignment]
    StateGraph = None  # type: ignore[misc,assignment]
    END = None  # type: ignore[misc,assignment]
    _DEEP_LIBS_AVAILABLE = False

logger = structlog.get_logger()


MAX_ITERATIONS = 4
QUALITY_THRESHOLD = 0.8
MAX_TIMELINE_EVENTS = 40
DEEP_MODEL = "gpt-5-mini"
LLM_STEP_TIMEOUT_SECONDS = 180
MAX_QUERY_LENGTH = 180
MIN_SYNTH_SECTIONS = 7
MAX_SYNTH_SECTIONS = 18
MAX_FOCUS_TERMS = 18

STOPWORDS = {
    "about", "after", "again", "against", "also", "among", "and", "are", "because",
    "been", "before", "being", "between", "both", "could", "does", "doing", "during",
    "each", "from", "further", "have", "having", "into", "just", "more", "most", "other",
    "over", "same", "should", "such", "than", "that", "their", "there", "these", "they",
    "this", "those", "through", "under", "very", "what", "when", "where", "which", "while",
    "with", "would", "world", "topic", "research", "prompt", "core", "question", "how",
    "did", "was", "were", "then", "onto", "across", "within", "without",
}

GENERIC_RESEARCH_TERMS = {
    "history", "timeline", "overview", "causes", "effects", "impact", "statistics",
    "evidence", "primary", "sources", "criticisms", "counterarguments", "comparison",
}


class CitationCandidate(BaseModel):
    url: str
    title: str = ""
    publisher: str = ""
    author: str = ""
    snippet: str = ""


class ResearchFinding(BaseModel):
    claim: str
    evidence: str = ""
    source_url: str = Field(default="", alias="sourceUrl")
    source_title: str = Field(default="", alias="sourceTitle")

    class Config:
        populate_by_name = True


class ResearcherStepOutput(BaseModel):
    summary: str = ""
    findings: list[ResearchFinding] = []
    citations: list[CitationCandidate] = []
    discovered_queries: list[str] = Field(default_factory=list, alias="discoveredQueries")

    class Config:
        populate_by_name = True


class CriticOutput(BaseModel):
    quality_score: float = Field(default=0.0, alias="qualityScore")
    feedback: str = ""
    next_queries: list[str] = Field(default_factory=list, alias="nextQueries")

    class Config:
        populate_by_name = True


class SynthClaim(BaseModel):
    text: str
    citation_ids: list[int] = Field(default_factory=list, alias="citationIds")
    confidence: str = "medium"

    class Config:
        populate_by_name = True


class SynthVisual(BaseModel):
    type: str = "image"
    query: str
    preferred_source: str = Field(default="wikimedia", alias="preferredSource")
    why_this_visual: str = Field(default="", alias="whyThisVisual")
    placement_hint: str = Field(default="support", alias="placementHint")

    class Config:
        populate_by_name = True


class SynthSection(BaseModel):
    heading: str
    summary_bullets: list[str] = Field(default_factory=list, alias="summaryBullets")
    claims: list[SynthClaim] = []
    key_dates: list[str] = Field(default_factory=list, alias="keyDates")
    visual_suggestions: list[SynthVisual] = Field(default_factory=list, alias="visualSuggestions")

    class Config:
        populate_by_name = True


class SynthesizerOutput(BaseModel):
    title: str
    summary: str = ""
    sections: list[SynthSection] = []
    citations: list[CitationCandidate] = []


@dataclass
class DeepResearchResult:
    snapshot: ResearchSnapshot
    raw_trace: str
    token_usage: dict[str, int] | None
    quality_score: float | None
    threshold_met: bool
    iterations_completed: int


def _merge_unique_queries(
    existing: list[str],
    incoming: list[str],
    *,
    max_size: int = 30,
) -> list[str]:
    """Merge query lists while preserving order and avoiding duplicates."""
    seen = {q.strip().lower() for q in existing if q.strip()}
    merged = list(existing)
    for query in incoming:
        norm = query.strip()
        if not norm:
            continue
        key = norm.lower()
        if key in seen:
            continue
        seen.add(key)
        merged.append(norm)
    return merged[:max_size]


def _truncate_at_word_boundary(text: str, max_len: int) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    if len(normalized) <= max_len:
        return normalized
    clipped = normalized[:max_len].rstrip()
    if " " in clipped:
        clipped = clipped.rsplit(" ", 1)[0]
    return clipped


def _topic_query_seed(topic: str) -> str:
    lines = [line.strip() for line in topic.splitlines() if line.strip()]
    cleaned_lines = [
        re.sub(
            r"^(research prompt|topic|core question)\s*:\s*",
            "",
            line,
            flags=re.IGNORECASE,
        ).strip()
        for line in lines
    ]
    cleaned_lines = [line for line in cleaned_lines if line]
    candidate = cleaned_lines[0] if cleaned_lines else topic.strip()
    # Keep search seed concise; overlong queries tend to degrade retrieval quality.
    return _truncate_at_word_boundary(candidate, 120)


def _extract_core_question(topic: str) -> str:
    lines = [line.strip() for line in topic.splitlines() if line.strip()]
    for idx, line in enumerate(lines):
        if re.match(r"^core question\s*:", line, flags=re.IGNORECASE):
            trailing = re.sub(r"^core question\s*:\s*", "", line, flags=re.IGNORECASE).strip()
            if trailing:
                return _truncate_at_word_boundary(trailing, 220)
            if idx + 1 < len(lines):
                return _truncate_at_word_boundary(lines[idx + 1], 220)
    for line in lines:
        if "?" in line:
            return _truncate_at_word_boundary(line, 220)
    return _truncate_at_word_boundary(_topic_query_seed(topic), 220)


def _tokenize_focus_text(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-]{2,}", text.lower())
    return [token for token in tokens if token not in STOPWORDS]


def _build_focus_terms(topic: str) -> list[str]:
    core_question = _extract_core_question(topic)
    seed_text = f"{_topic_query_seed(topic)} {core_question}"
    tokens = _tokenize_focus_text(seed_text)
    terms: list[str] = []
    seen: set[str] = set()

    for token in tokens:
        if token in seen:
            continue
        seen.add(token)
        terms.append(token)
        if len(terms) >= MAX_FOCUS_TERMS:
            break

    return terms


def _sanitize_query(query: str) -> str:
    cleaned = query.strip().strip("\"'`")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return _truncate_at_word_boundary(cleaned, MAX_QUERY_LENGTH)


def _derive_section_targets(
    request_data: dict[str, Any],
    *,
    findings_count: int,
    iteration_count: int,
) -> tuple[int, int, int]:
    output_prefs = request_data.get("output_prefs")
    requested_max = 8
    if isinstance(output_prefs, dict):
        maybe_max = output_prefs.get("max_sections")
        if isinstance(maybe_max, int):
            requested_max = maybe_max

    requested_max = max(6, min(requested_max, MAX_SYNTH_SECTIONS))
    complexity_bonus = min(4, findings_count // 10)
    iteration_bonus = min(2, max(0, iteration_count - 1))
    target = min(
        MAX_SYNTH_SECTIONS,
        max(MIN_SYNTH_SECTIONS, requested_max + complexity_bonus + iteration_bonus),
    )
    lower = max(MIN_SYNTH_SECTIONS, target - 2)
    upper = min(MAX_SYNTH_SECTIONS, target + 2)
    return lower, upper, target


def _normalize_visual_query(query: str, heading: str) -> str:
    raw = query.strip() or heading.strip()
    raw = re.sub(r"^(research prompt|topic|core question)\s*:\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"[\"'`?]", "", raw)
    raw = re.sub(r"\s+", " ", raw).strip()
    if not raw:
        return ""
    return _truncate_at_word_boundary(raw, 90)


def _fallback_visual_query(heading: str, claims: list[str]) -> str:
    seed = heading.strip()
    if not seed and claims:
        seed = claims[0]
    seed = _truncate_at_word_boundary(re.sub(r"\s+", " ", seed), 70)
    if not seed:
        seed = "historical context"
    return f"{seed} archival image"


def _focus_relevance_score(text: str, focus_terms: list[str]) -> float:
    if not focus_terms:
        return 1.0
    haystack = re.sub(r"\s+", " ", text.lower())
    hits = 0.0
    for term in focus_terms:
        if re.search(rf"\b{re.escape(term)}\b", haystack):
            hits += 1.0
    denominator = max(3.0, min(9.0, float(len(focus_terms))))
    return min(1.0, hits / denominator)


def _filter_findings_by_focus(
    findings: list[ResearchFinding],
    focus_terms: list[str],
) -> tuple[list[ResearchFinding], int]:
    kept: list[ResearchFinding] = []
    dropped = 0
    for finding in findings:
        text = f"{finding.claim} {finding.evidence}"
        score = _focus_relevance_score(text, focus_terms)
        if score >= 0.11:
            kept.append(finding)
        else:
            dropped += 1
    if not kept:
        return findings[:4], max(0, len(findings) - 4)
    return kept, dropped


def _filter_queries_by_focus(
    queries: list[str],
    *,
    focus_terms: list[str],
    topic_seed: str,
) -> tuple[list[str], int]:
    kept: list[str] = []
    rewritten = 0
    for raw_query in queries:
        query = _sanitize_query(raw_query)
        if not query:
            continue
        score = _focus_relevance_score(query, focus_terms)
        query_tokens = set(_tokenize_focus_text(query))
        has_generic_research_intent = any(token in GENERIC_RESEARCH_TERMS for token in query_tokens)
        if score >= 0.08 or has_generic_research_intent:
            kept.append(query)
            continue

        rewritten += 1
        recentered = _sanitize_query(f"{topic_seed} {query}")
        if recentered:
            kept.append(recentered)

    return _merge_unique_queries([], kept, max_size=12), rewritten


def _section_focus_score(section: ResearchSection, focus_terms: list[str]) -> float:
    section_text = " ".join(
        [
            section.heading,
            " ".join(section.summary_bullets[:4]),
            " ".join(claim.text for claim in section.claims[:4]),
        ]
    )
    return _focus_relevance_score(section_text, focus_terms)


def _filter_sections_by_focus(
    sections: list[ResearchSection],
    focus_terms: list[str],
) -> tuple[list[ResearchSection], int]:
    kept: list[ResearchSection] = []
    dropped = 0
    for section in sections:
        score = _section_focus_score(section, focus_terms)
        if score >= 0.11:
            kept.append(section)
        else:
            dropped += 1

    if not kept:
        return sections[:8], max(0, len(sections) - 8)
    return kept, dropped


def _should_continue_loop(
    *,
    quality_score: float | None,
    iteration: int,
    max_iterations: int,
    quality_threshold: float,
) -> bool:
    """True when the loop should continue with another researcher pass."""
    score = quality_score or 0.0
    if iteration >= max_iterations:
        return False
    return score < quality_threshold


def validate_snapshot_claim_citations(snapshot: ResearchSnapshot) -> list[str]:
    """Return warnings for claims that fail citation validity checks."""
    warnings: list[str] = []
    valid_indexes = set(range(len(snapshot.citations)))
    valid_url_indexes = {
        i
        for i, citation in enumerate(snapshot.citations)
        if citation.url.startswith("http://") or citation.url.startswith("https://")
    }

    for section in snapshot.sections:
        for claim in section.claims:
            if not claim.citation_ids:
                warnings.append(
                    f"Claim missing citation: '{claim.text[:80]}'"
                )
                continue
            missing = [idx for idx in claim.citation_ids if idx not in valid_indexes]
            if missing:
                warnings.append(
                    f"Claim references missing citation indexes {missing}: '{claim.text[:80]}'"
                )
            invalid_urls = [idx for idx in claim.citation_ids if idx not in valid_url_indexes]
            if invalid_urls:
                warnings.append(
                    f"Claim references citations without valid HTTP/HTTPS URLs {invalid_urls}: "
                    f"'{claim.text[:80]}'"
                )
    return warnings


class DeepResearchService:
    """Runs the deep research multi-agent loop."""

    def __init__(self, repo: Repository) -> None:
        self._repo = repo
        self._web_llm: Any = None
        self._research_structured_llm: Any = None
        self._critic_llm: Any = None
        self._synth_llm: Any = None

    def _ensure_dependencies(self) -> None:
        if not _DEEP_LIBS_AVAILABLE:
            raise ProviderError(
                "Deep research dependencies missing. Install langchain-core, "
                "langchain-openai, and langgraph.",
                "openai",
            )

    def _ensure_llms(self) -> None:
        if self._web_llm is not None:
            return

        self._ensure_dependencies()

        api_key = get_api_key("openai")
        if not api_key:
            raise ProviderError("OpenAI API key not configured.", "openai")

        base = ChatOpenAI(model=DEEP_MODEL, temperature=0.1, api_key=api_key)
        self._web_llm = base.bind(
            tools=[{"type": "web_search_preview"}]
        )
        self._research_structured_llm = base.with_structured_output(ResearcherStepOutput)
        self._critic_llm = base.with_structured_output(CriticOutput)
        self._synth_llm = ChatOpenAI(
            model=DEEP_MODEL,
            temperature=0.2,
            api_key=api_key,
        ).with_structured_output(SynthesizerOutput)

    async def execute(
        self,
        *,
        run_id: str,
        topic: str,
        audience: str,
        tone: str,
        request_data: dict[str, Any],
    ) -> DeepResearchResult:
        """Run the deep research workflow and return a canonical snapshot."""
        self._ensure_llms()
        focus_terms = _build_focus_terms(topic)
        core_question = _extract_core_question(topic)

        initial_state: dict[str, Any] = {
            "run_id": run_id,
            "topic": topic,
            "core_question": core_question,
            "focus_terms": focus_terms,
            "audience": audience,
            "tone": tone,
            "iteration": 0,
            "max_iterations": MAX_ITERATIONS,
            "quality_score": None,
            "quality_threshold": QUALITY_THRESHOLD,
            "query_queue": [],
            "findings": [],
            "citations": [],
            "critic_feedback_history": [],
            "warnings": [],
            "timeline_events": [],
            "token_usage_accumulator": {},
            "raw_trace_parts": [],
            "next_action": "researcher_step",
            "step_number": 0,
            "snapshot_json": None,
            "threshold_met": False,
            "request_data": request_data,
        }

        workflow = self._build_graph()
        final_state = await workflow.ainvoke(initial_state)

        snapshot_json = final_state.get("snapshot_json")
        if not snapshot_json:
            raise ProviderError("Deep research failed to generate snapshot JSON", "openai")

        snapshot = ResearchSnapshot.model_validate(snapshot_json)

        # Always append validator warnings (non-fatal for v1).
        citation_warnings = validate_snapshot_claim_citations(snapshot)
        if citation_warnings:
            snapshot.warnings.extend(citation_warnings)

        raw_trace = "\n\n".join(final_state.get("raw_trace_parts", []))
        quality = final_state.get("quality_score")
        threshold_met = bool(quality is not None and quality >= QUALITY_THRESHOLD)

        return DeepResearchResult(
            snapshot=snapshot,
            raw_trace=raw_trace,
            token_usage=final_state.get("token_usage_accumulator"),
            quality_score=quality,
            threshold_met=threshold_met,
            iterations_completed=final_state.get("iteration", 0),
        )

    def _build_graph(self) -> Any:
        """Build and compile the LangGraph state machine."""
        graph = StateGraph(dict)

        graph.add_node("seed_queries", self._node_seed_queries)
        graph.add_node("researcher_step", self._node_researcher_step)
        graph.add_node("critic_step", self._node_critic_step)
        graph.add_node("decision_gate", self._node_decision_gate)
        graph.add_node("synthesizer_step", self._node_synthesizer_step)
        graph.add_node("finalize", self._node_finalize)

        graph.set_entry_point("seed_queries")
        graph.add_edge("seed_queries", "researcher_step")
        graph.add_edge("researcher_step", "critic_step")
        graph.add_edge("critic_step", "decision_gate")

        graph.add_conditional_edges(
            "decision_gate",
            self._route_after_decision,
            {
                "researcher_step": "researcher_step",
                "synthesizer_step": "synthesizer_step",
            },
        )
        graph.add_conditional_edges(
            "synthesizer_step",
            self._route_after_synthesis,
            {
                "researcher_step": "researcher_step",
                "finalize": "finalize",
            },
        )
        graph.add_edge("finalize", END)

        return graph.compile()

    async def _node_seed_queries(self, state: dict[str, Any]) -> dict[str, Any]:
        topic = _topic_query_seed(state["topic"])
        core_question = state.get("core_question", "")
        seed = [
            topic,
            f"{topic} latest statistics",
            f"{topic} history",
            f"{topic} primary sources",
            f"{topic} criticisms",
            f"{topic} opposing viewpoints",
        ]
        if core_question:
            seed.append(core_question)
        state["query_queue"] = _merge_unique_queries(state["query_queue"], seed)

        await self._emit_event(
            state,
            agent="system",
            event_kind="status",
            message=f"Seeded {len(state['query_queue'])} deep-research queries.",
            progress=0.12,
        )
        return state

    async def _node_researcher_step(self, state: dict[str, Any]) -> dict[str, Any]:
        queue: list[str] = state["query_queue"]
        selected = queue[:3] if queue else [_topic_query_seed(state["topic"])]
        selected = [_sanitize_query(query) for query in selected]
        selected = [query for query in selected if query]
        if not selected:
            selected = [_topic_query_seed(state["topic"])]
        state["query_queue"] = queue[3:] if len(queue) > 3 else []

        for query in selected:
            await self._emit_event(
                state,
                agent="researcher",
                event_kind="search",
                message=f"Searching for '{query}'...",
                iteration=state["iteration"] + 1,
                progress=min(0.2 + (state["iteration"] * 0.1), 0.62),
            )

        notes = await self._run_web_research(
            topic=state["topic"],
            core_question=state.get("core_question", ""),
            focus_terms=state.get("focus_terms", []),
            audience=state["audience"],
            tone=state["tone"],
            queries=selected,
            findings=state["findings"],
        )

        structured = await self._parse_research_notes(
            topic=state["topic"],
            core_question=state.get("core_question", ""),
            focus_terms=state.get("focus_terms", []),
            notes=notes,
        )
        focus_terms: list[str] = state.get("focus_terms", [])
        filtered_findings, dropped_findings = _filter_findings_by_focus(
            structured.findings,
            focus_terms,
        )
        filtered_queries, rewritten_queries = _filter_queries_by_focus(
            structured.discovered_queries,
            focus_terms=focus_terms,
            topic_seed=_topic_query_seed(state["topic"]),
        )

        state["raw_trace_parts"].append(notes)
        state["findings"].extend([f.model_dump(by_alias=True) for f in filtered_findings])
        state["citations"] = self._merge_citations(state["citations"], structured.citations)
        state["query_queue"] = _merge_unique_queries(
            state["query_queue"],
            filtered_queries,
        )

        await self._emit_event(
            state,
            agent="researcher",
            event_kind="read",
            message=(
                f"Researcher added {len(filtered_findings)} high-relevance findings and "
                f"{len(structured.citations)} citations."
            ),
            iteration=state["iteration"] + 1,
            progress=min(0.3 + (state["iteration"] * 0.1), 0.68),
        )
        if dropped_findings > 0 or rewritten_queries > 0:
            await self._emit_event(
                state,
                agent="system",
                event_kind="status",
                message=(
                    f"Focus guard filtered {dropped_findings} off-topic findings and "
                    f"recentered {rewritten_queries} search queries."
                ),
                iteration=state["iteration"] + 1,
                progress=min(0.32 + (state["iteration"] * 0.1), 0.7),
            )
        return state

    async def _node_critic_step(self, state: dict[str, Any]) -> dict[str, Any]:
        critic_output = await self._run_critic(state)
        quality = max(0.0, min(1.0, critic_output.quality_score))
        state["quality_score"] = quality
        state["iteration"] += 1
        state["critic_feedback_history"].append(critic_output.feedback)
        state["query_queue"] = _merge_unique_queries(
            state["query_queue"],
            critic_output.next_queries,
        )
        state["threshold_met"] = quality >= state["quality_threshold"]

        await self._emit_event(
            state,
            agent="critic",
            event_kind="critique",
            message=(
                f"Critic score: {quality:.2f}. "
                f"{critic_output.feedback or 'No additional feedback.'}"
            ),
            iteration=state["iteration"],
            quality_score=quality,
            progress=min(0.4 + (state["iteration"] * 0.1), 0.75),
        )
        return state

    async def _node_decision_gate(self, state: dict[str, Any]) -> dict[str, Any]:
        continue_loop = _should_continue_loop(
            quality_score=state.get("quality_score"),
            iteration=state["iteration"],
            max_iterations=state["max_iterations"],
            quality_threshold=state["quality_threshold"],
        )
        state["next_action"] = "researcher_step" if continue_loop else "synthesizer_step"
        decision_msg = (
            "Critic requested more coverage. Continuing research loop."
            if continue_loop
            else "Quality threshold met or max iterations reached. Moving to synthesis."
        )
        await self._emit_event(
            state,
            agent="system",
            event_kind="status",
            message=decision_msg,
            iteration=state["iteration"],
            quality_score=state.get("quality_score"),
            progress=min(0.45 + (state["iteration"] * 0.1), 0.78),
        )
        return state

    async def _node_synthesizer_step(self, state: dict[str, Any]) -> dict[str, Any]:
        await self._emit_event(
            state,
            agent="synthesizer",
            event_kind="synthesize",
            message="Synthesizing final research snapshot...",
            iteration=state["iteration"],
            quality_score=state.get("quality_score"),
            progress=0.82,
        )

        synthesis = await self._run_synthesizer(state)
        snapshot = self._snapshot_from_synthesis(
            synthesis=synthesis,
            request_data=state["request_data"],
            quality_score=state.get("quality_score"),
            iteration_count=state["iteration"],
            warnings=list(state["warnings"]),
            focus_terms=state.get("focus_terms", []),
        )

        citation_warnings = validate_snapshot_claim_citations(snapshot)
        if citation_warnings and state["iteration"] < state["max_iterations"]:
            gap_queries = self._citation_gap_queries(snapshot)
            state["warnings"].append(
                "Citation validator found claim-level gaps; continuing loop for another pass."
            )
            state["warnings"].extend(citation_warnings)
            state["query_queue"] = _merge_unique_queries(state["query_queue"], gap_queries)
            state["next_action"] = "researcher_step"
            await self._emit_event(
                state,
                agent="critic",
                event_kind="critique",
                message=(
                    "Citation checks found unresolved claim coverage. "
                    "Researcher will run again."
                ),
                iteration=state["iteration"],
                quality_score=state.get("quality_score"),
                progress=0.7,
            )
            return state

        if citation_warnings:
            snapshot.warnings.extend(citation_warnings)
        if (state.get("quality_score") or 0.0) < state["quality_threshold"]:
            snapshot.warnings.append(
                "Quality threshold not reached before max iterations; using best-effort synthesis."
            )

        state["snapshot_json"] = snapshot.model_dump(by_alias=True)
        state["next_action"] = "finalize"
        return state

    async def _node_finalize(self, state: dict[str, Any]) -> dict[str, Any]:
        await self._emit_event(
            state,
            agent="system",
            event_kind="status",
            message="Deep research loop complete.",
            iteration=state["iteration"],
            quality_score=state.get("quality_score"),
            progress=0.88,
        )
        return state

    def _route_after_decision(
        self,
        state: dict[str, Any],
    ) -> Literal["researcher_step", "synthesizer_step"]:
        return state.get("next_action", "synthesizer_step")

    def _route_after_synthesis(
        self,
        state: dict[str, Any],
    ) -> Literal["researcher_step", "finalize"]:
        return state.get("next_action", "finalize")

    async def _run_web_research(
        self,
        *,
        topic: str,
        core_question: str,
        focus_terms: list[str],
        audience: str,
        tone: str,
        queries: list[str],
        findings: list[dict[str, Any]],
    ) -> str:
        findings_preview = "\n".join(
            f"- {item.get('claim', '')[:160]}" for item in findings[-8:]
        )
        prompt = (
            "You are the Researcher agent. Use web search tools to gather factual findings.\n"
            f"Topic: {topic}\nAudience: {audience}\nTone: {tone}\n"
            f"Core question: {core_question}\n"
            f"Focus terms: {', '.join(focus_terms[:10])}\n"
            f"Queries to execute now: {queries}\n\n"
            "Existing findings:\n"
            f"{findings_preview or '- none'}\n\n"
            "Focus rules:\n"
            "- Prioritize high-level, presentation-worthy facts.\n"
            "- Prefer macro causes, consequences, trends, institutions, and timeline shifts.\n"
            "- Avoid tangential anecdotes or narrow trivia "
            "unless they directly answer the core question.\n\n"
            "Return concise notes with: facts, source URLs, and potential follow-up terms."
        )
        response = await self._ainvoke_with_timeout(
            self._web_llm.ainvoke(
                [
                    SystemMessage(content="You are a rigorous web-grounded researcher."),
                    HumanMessage(content=prompt),
                ]
            ),
            step_name="researcher.web_search",
        )
        return self._message_to_text(response.content)

    async def _parse_research_notes(
        self,
        *,
        topic: str,
        core_question: str,
        focus_terms: list[str],
        notes: str,
    ) -> ResearcherStepOutput:
        parser_prompt = (
            "Convert these web research notes into structured JSON.\n"
            "Rules:\n"
            "- Keep findings factual and concise.\n"
            "- Keep findings high-level and aligned to the core question.\n"
            "- Exclude tangential or anecdotal details not essential for slide narrative.\n"
            "- Include citations with URL/title/publisher when possible.\n"
            "- Include 3-8 discovered queries if there are obvious gaps.\n"
        )
        result = await self._ainvoke_with_timeout(
            self._research_structured_llm.ainvoke(
                [
                    SystemMessage(content=parser_prompt),
                    HumanMessage(
                        content=(
                            f"Topic: {topic}\n"
                            f"Core question: {core_question}\n"
                            f"Focus terms: {', '.join(focus_terms[:10])}\n\n"
                            f"Notes:\n{notes}"
                        )
                    ),
                ]
            ),
            step_name="researcher.parse_notes",
        )
        return result

    async def _run_critic(self, state: dict[str, Any]) -> CriticOutput:
        findings_preview = "\n".join(
            f"- {item.get('claim', '')[:180]} (src: {item.get('sourceUrl', '')})"
            for item in state["findings"][-20:]
        )
        citations_preview = "\n".join(
            f"- {c.get('title', '')} | {c.get('url', '')}"
            for c in state["citations"][-20:]
        )

        prompt = (
            "You are the Critic agent. Review accumulated research quality for slide deck use.\n"
            f"Topic: {state['topic']}\n"
            f"Core question: {state.get('core_question', '')}\n"
            f"Focus terms: {', '.join(state.get('focus_terms', [])[:10])}\n"
            f"Iteration: {state['iteration'] + 1}/{state['max_iterations']}\n"
            "Score quality from 0.0 to 1.0. If score < 0.8, provide targeted next queries.\n"
            "Penalize vagueness, bias, missing citations, and topic drift.\n"
            "If findings drift from the core question, force score <= 0.65 "
            "and suggest recentering queries.\n\n"
            f"Findings:\n{findings_preview or '- none'}\n\n"
            f"Citations:\n{citations_preview or '- none'}"
        )

        return await self._ainvoke_with_timeout(
            self._critic_llm.ainvoke(
                [
                    SystemMessage(
                        content="You are harsh and specific. Return structured output only."
                    ),
                    HumanMessage(content=prompt),
                ]
            ),
            step_name="critic.evaluate",
        )

    async def _run_synthesizer(self, state: dict[str, Any]) -> SynthesizerOutput:
        min_sections, max_sections, target_sections = _derive_section_targets(
            state["request_data"],
            findings_count=len(state["findings"]),
            iteration_count=state["iteration"],
        )
        findings_preview = "\n".join(
            f"- {item.get('claim', '')} | evidence: {item.get('evidence', '')}"
            for item in state["findings"][-60:]
        )
        citations_preview = "\n".join(
            f"- {c.get('title', '')} | {c.get('url', '')} | {c.get('publisher', '')}"
            for c in state["citations"][-80:]
        )

        prompt = (
            "You are the Synthesizer agent. Build a final JSON-ready research snapshot input.\n"
            "Requirements:\n"
            f"- Produce {min_sections} to {max_sections} sections "
            f"(target around {target_sections}).\n"
            "- Use more sections when the topic is broad or multi-period.\n"
            "- Keep each section title specific and non-generic.\n"
            "- Keep section scope tightly aligned to the core question.\n"
            "- For each section: provide 2-5 concise summary bullets.\n"
            "- For each section: provide at least 2 claims when evidence exists.\n"
            "- Every claim must include at least one citationIds reference.\n"
            "- citationIds must index into the citations array (0-based).\n"
            "- Keep citations verifiable with URLs.\n\n"
            "Visual quality requirements:\n"
            "- Every section should include at least one visual suggestion.\n"
            "- Visual queries must be short, concrete noun phrases (3-8 words).\n"
            "- Prefer specific entities, places, events, or years over generic wording.\n"
            "- Choose map/timeline/chart types when evidence is "
            "geographic/temporal/quantitative.\n\n"
            f"Topic: {state['topic']}\n"
            f"Core question: {state.get('core_question', '')}\n"
            f"Focus terms: {', '.join(state.get('focus_terms', [])[:10])}\n"
            f"Audience: {state['audience']}\nTone: {state['tone']}\n"
            f"Quality score from critic: {state.get('quality_score')}\n\n"
            f"Findings:\n{findings_preview or '- none'}\n\n"
            f"Citations:\n{citations_preview or '- none'}"
        )
        return await self._ainvoke_with_timeout(
            self._synth_llm.ainvoke(
                [
                    SystemMessage(
                        content="Produce high-quality structured output for slide generation."
                    ),
                    HumanMessage(content=prompt),
                ]
            ),
            step_name="synthesizer.compose",
        )

    def _snapshot_from_synthesis(
        self,
        *,
        synthesis: SynthesizerOutput,
        request_data: dict[str, Any],
        quality_score: float | None,
        iteration_count: int,
        warnings: list[str],
        focus_terms: list[str],
    ) -> ResearchSnapshot:
        citations = [
            Citation(
                url=c.url,
                title=c.title,
                publisher=c.publisher,
                author=c.author,
                snippet=c.snippet,
            )
            for c in synthesis.citations
            if c.url
        ]

        if not citations:
            # Guarantee at least one citation object so indexes can be resolved.
            citations = [
                Citation(
                    url="https://example.com/source-unavailable",
                    title="Source URL unavailable",
                    publisher="Unknown",
                    snippet="Synthesizer did not provide verifiable citation URLs.",
                )
            ]

        sections: list[ResearchSection] = []
        for sec in synthesis.sections:
            claims: list[Claim] = []
            for claim in sec.claims:
                citation_ids = [idx for idx in claim.citation_ids if 0 <= idx < len(citations)]
                claims.append(
                    Claim(
                        text=claim.text,
                        citationIds=citation_ids,
                        confidence=claim.confidence,
                    )
                )
            visuals: list[VisualSuggestion] = []
            for visual in sec.visual_suggestions:
                normalized_query = _normalize_visual_query(visual.query, sec.heading)
                if not normalized_query:
                    continue
                visuals.append(
                    VisualSuggestion(
                        type=visual.type,
                        query=normalized_query,
                        preferredSource=visual.preferred_source,
                        whyThisVisual=visual.why_this_visual,
                        placementHint=visual.placement_hint,
                    )
                )
            if not visuals:
                claims_for_visual = [claim.text for claim in claims]
                visuals = [
                    VisualSuggestion(
                        type="image",
                        query=_fallback_visual_query(sec.heading, claims_for_visual),
                        preferredSource="wikimedia",
                        whyThisVisual="Representative visual for the section topic.",
                        placementHint="support",
                    )
                ]

            summary_bullets = [bullet for bullet in sec.summary_bullets if bullet.strip()][:6]
            if len(summary_bullets) < 2:
                claim_fallback = [claim.text for claim in claims][: 2 - len(summary_bullets)]
                summary_bullets.extend(claim_fallback)
            sections.append(
                ResearchSection(
                    heading=sec.heading,
                    summaryBullets=summary_bullets,
                    claims=claims,
                    keyDates=sec.key_dates[:8],
                    visualSuggestions=visuals,
                )
            )

        sections, dropped_sections = _filter_sections_by_focus(sections, focus_terms)
        if dropped_sections > 0:
            warnings.append(
                f"Removed {dropped_sections} low-relevance sections to keep deck focus aligned."
            )

        if not sections:
            sections = [
                ResearchSection(
                    heading="Key Findings",
                    summaryBullets=[
                        "Research completed in deep mode with constrained synthesis output."
                    ],
                    claims=[],
                    keyDates=[],
                    visualSuggestions=[],
                )
            ]

        return ResearchSnapshot(
            title=synthesis.title or request_data.get("topic", "Research Report"),
            summary=synthesis.summary,
            provider=ProviderInfo(id="openai", model=DEEP_MODEL),
            request=request_data,
            sections=sections,
            citations=citations,
            warnings=warnings,
            qualityScore=quality_score,
            researchMode="agentic",
            iterationCount=iteration_count,
        )

    def _merge_citations(
        self,
        current: list[dict[str, str]],
        incoming: list[CitationCandidate],
    ) -> list[dict[str, str]]:
        merged = list(current)
        seen = {c.get("url", "").strip().lower() for c in merged if c.get("url")}
        for citation in incoming:
            url = citation.url.strip()
            if not url:
                continue
            key = url.lower()
            if key in seen:
                continue
            seen.add(key)
            merged.append(citation.model_dump())
        return merged

    def _citation_gap_queries(self, snapshot: ResearchSnapshot) -> list[str]:
        queries: list[str] = []
        for section in snapshot.sections[:4]:
            keyword = re.sub(r"\s+", " ", section.heading).strip()
            if keyword:
                queries.append(f"{keyword} primary source")
                queries.append(f"{keyword} dataset")
        return _merge_unique_queries([], queries, max_size=8)

    async def _ainvoke_with_timeout(
        self,
        invoke_coro: Any,
        *,
        step_name: str,
    ) -> Any:
        try:
            return await asyncio.wait_for(invoke_coro, timeout=LLM_STEP_TIMEOUT_SECONDS)
        except TimeoutError as exc:
            raise ProviderError(
                (
                    f"Deep research step '{step_name}' timed out after "
                    f"{LLM_STEP_TIMEOUT_SECONDS}s."
                ),
                "openai",
            ) from exc

    async def _emit_event(
        self,
        state: dict[str, Any],
        *,
        agent: Literal["researcher", "critic", "synthesizer", "system"],
        event_kind: Literal["search", "read", "critique", "synthesize", "status"],
        message: str,
        progress: float,
        iteration: int | None = None,
        quality_score: float | None = None,
    ) -> None:
        run_id = state["run_id"]
        ts = datetime.now(UTC).isoformat()
        state["step_number"] += 1
        step_number = state["step_number"]
        iter_no = state["iteration"] if iteration is None else iteration
        score = state.get("quality_score") if quality_score is None else quality_score

        payload = {
            "message": message,
            "agent": agent,
            "event_kind": event_kind,
            "iteration": iter_no,
            "quality_score": score,
            "timestamp": ts,
        }
        row = ResearchIterationRow(
            id=generate_id("research_run"),
            run_id=run_id,
            step_number=step_number,
            agent=agent,
            content=json.dumps(payload, separators=(",", ":")),
        )
        await self._repo.create_research_iteration(row)

        state["timeline_events"].append(payload)
        if len(state["timeline_events"]) > MAX_TIMELINE_EVENTS:
            state["timeline_events"] = state["timeline_events"][-MAX_TIMELINE_EVENTS:]

        await progress_manager.broadcast("research_progress", {
            "id": run_id,  # backward compatibility for current frontend
            "run_id": run_id,
            "progress": max(0.0, min(progress, 1.0)),
            "stage": event_kind,
            "agent": agent,
            "message": message,
            "iteration": iter_no,
            "quality_score": score,
            "event_kind": event_kind,
            "timestamp": ts,
        })

    def _message_to_text(self, content: Any) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                    continue
                if isinstance(item, dict):
                    text = item.get("text")
                    if isinstance(text, str):
                        parts.append(text)
                        continue
                    if isinstance(text, dict):
                        value = text.get("value")
                        if isinstance(value, str):
                            parts.append(value)
            return "\n".join(parts).strip()
        return str(content)
