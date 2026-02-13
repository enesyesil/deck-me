"""Deck service — orchestrates plan → render → deck artifact."""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

import structlog

from app.db.models import DeckArtifactRow
from app.models.deck import DeckArtifact, DeckCreateRequest, Slide, SlidePlan, VisualSlot
from app.models.research import ResearchSnapshot
from app.planner.planner_service import PlannerService
from app.renderer.deck_renderer import DeckRenderer
from app.services.media_service import MediaSearchService
from app.utils.ids import generate_id
from app.utils.paths import deck_dir, research_dir
from app.ws.progress import progress_manager

logger = structlog.get_logger()

if TYPE_CHECKING:
    from app.db.repository import Repository
    from app.models.media import MediaAsset

_TOKEN_RE = re.compile(r"[a-z0-9]{3,}")
_ENTITY_PHRASE_RE = re.compile(
    r"\b(?:[A-Z][a-z]{2,}|[A-Z]{2,}|[IVX]{1,4})(?:\s+(?:[A-Z][a-z]{2,}|[A-Z]{2,}|[IVX]{1,4}|[0-9]{2,4})){0,3}\b"
)

_LOGO_TERMS = {"logo", "icon", "seal", "symbol"}
_STRICT_RELEVANCE_THRESHOLD = 4.5
_RELAXED_RELEVANCE_THRESHOLD = 2.5
_MIN_IMAGE_COVERAGE = 0.9
_TOPIC_QUERY_BUDGET = 8
_TOPIC_RESULTS_PER_QUERY = 12
_IMAGE_TARGET_GAP = 2


class _SlotSelectionResult:
    def __init__(self, *, chosen_asset: MediaAsset | None, chosen_query: str, chosen_score: float, query_calls: int) -> None:
        self.chosen_asset = chosen_asset
        self.chosen_query = chosen_query
        self.chosen_score = chosen_score
        self.query_calls = query_calls


def _simplify_media_query(query: str) -> str:
    cleaned = re.sub(r"[\"'`]", "", query or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned.split()) <= 10:
        return cleaned
    return " ".join(cleaned.split()[:10])


def _query_keywords(text: str) -> set[str]:
    return {token for token in _TOKEN_RE.findall((text or "").lower())}


def _extract_entity_phrases(*texts: str) -> list[str]:
    phrases: list[str] = []
    seen: set[str] = set()
    for text in texts:
        for raw in _ENTITY_PHRASE_RE.findall(text or ""):
            phrase = _simplify_media_query(raw)
            if not phrase:
                continue
            key = phrase.lower()
            if key in seen:
                continue
            seen.add(key)
            phrases.append(phrase)
            if len(phrases) >= 6:
                return phrases
    return phrases


def _fallback_slide_query(slide_title: str, topic_title: str) -> str:
    combined = _simplify_media_query(f"{slide_title} {topic_title}".strip())
    if combined:
        return combined
    return _simplify_media_query(slide_title.strip()) or "historical event"


def _topic_media_queries(
    topic_title: str,
    *,
    topic_summary: str = "",
) -> list[str]:
    summary_snippet = _simplify_media_query(" ".join((topic_summary or "").split()[:8]))
    entities = _extract_entity_phrases(topic_title, topic_summary)

    candidates = [
        _simplify_media_query(topic_title),
        _simplify_media_query(f"{topic_title} photograph"),
        _simplify_media_query(f"{topic_title} history"),
        _simplify_media_query(f"{topic_title} map"),
        _simplify_media_query(f"{topic_title} architecture"),
    ]
    if summary_snippet:
        candidates.append(_simplify_media_query(f"{topic_title} {summary_snippet}"))
    candidates.extend(_simplify_media_query(phrase) for phrase in entities)

    deduped: list[str] = []
    seen: set[str] = set()
    for query in candidates:
        if not query:
            continue
        key = query.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(query)
    return deduped[:_TOPIC_QUERY_BUDGET]


def _asset_identity_key(asset: MediaAsset) -> str:
    return (asset.page_url or asset.source_url or asset.title).strip().lower()


def _candidate_media_queries(
    base_query: str,
    *,
    slide_title: str,
    topic_title: str,
    bullets: list[str] | None = None,
    speaker_notes: str = "",
    broad: bool = False,
) -> list[str]:
    del speaker_notes
    bullets = bullets or []
    lead_bullet = _simplify_media_query(bullets[0]) if bullets else ""
    entities = _extract_entity_phrases(slide_title, " ".join(bullets[:2]), topic_title)

    candidates = [
        _simplify_media_query(base_query),
        _simplify_media_query(f"portrait {slide_title}") if broad else "",
        _simplify_media_query(f"{topic_title} map") if broad else "",
        _simplify_media_query(slide_title),
        _fallback_slide_query(slide_title, topic_title),
        _simplify_media_query(topic_title),
    ]
    if lead_bullet:
        candidates.append(_simplify_media_query(f"{slide_title} {lead_bullet}"))
    for phrase in entities:
        candidates.append(_simplify_media_query(phrase))

    if broad:
        candidates.extend(
            [
                _simplify_media_query(f"{topic_title} map"),
                _simplify_media_query(f"{slide_title} map"),
                _simplify_media_query(f"{topic_title} photo"),
            ]
        )

    deduped: list[str] = []
    seen: set[str] = set()
    for query in candidates:
        if not query:
            continue
        key = query.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(query)

    if broad and not any("portrait" in q.lower() for q in deduped):
        deduped.insert(0, _simplify_media_query(f"portrait {slide_title}"))

    return deduped[: (12 if broad else 8)]


def _media_asset_score(
    asset: MediaAsset,
    *,
    query_terms: set[str] | None = None,
    year_terms: set[str] | None = None,
    topic_terms: set[str] | None = None,
    concept_terms: set[str] | None = None,
    context_terms: set[str] | None = None,
    entity_terms: set[str] | None = None,
    entity_phrases: list[str] | None = None,
) -> float:
    del year_terms, topic_terms, concept_terms, context_terms, entity_terms, entity_phrases

    width = max(asset.width, 0)
    height = max(asset.height, 0)
    area = width * height
    mime = (asset.mime_type or "").lower()
    title = (asset.title or "").lower()

    score = 0.0

    if area >= 1600 * 900:
        score += 3.0
    elif area >= 1200 * 700:
        score += 2.0
    elif area > 0:
        score += 1.0

    if mime in {"image/jpeg", "image/jpg", "image/png", "image/webp"}:
        score += 1.0

    if any(term in title for term in _LOGO_TERMS):
        score -= 2.0

    if query_terms:
        corpus_terms = _query_keywords(f"{asset.title or ''} {asset.page_url or ''}")
        overlap = len(corpus_terms & query_terms)
        if overlap == 0:
            score -= 2.0
        else:
            score += min(overlap, 4) * 1.2

    return score


def _select_best_media_asset_with_score(
    assets: list[MediaAsset],
    *,
    query_terms: set[str] | None = None,
    year_terms: set[str] | None = None,
    topic_terms: set[str] | None = None,
    concept_terms: set[str] | None = None,
    context_terms: set[str] | None = None,
    entity_terms: set[str] | None = None,
    entity_phrases: list[str] | None = None,
) -> tuple[MediaAsset | None, float]:
    if not assets:
        return None, float("-inf")

    best: MediaAsset | None = None
    best_score = float("-inf")
    for asset in assets:
        score = _media_asset_score(
            asset,
            query_terms=query_terms,
            year_terms=year_terms,
            topic_terms=topic_terms,
            concept_terms=concept_terms,
            context_terms=context_terms,
            entity_terms=entity_terms,
            entity_phrases=entity_phrases,
        )
        if score > best_score:
            best = asset
            best_score = score

    return best, best_score


def _select_best_media_asset(
    assets: list[MediaAsset],
    *,
    query_terms: set[str] | None = None,
) -> MediaAsset | None:
    best, _ = _select_best_media_asset_with_score(assets, query_terms=query_terms)
    return best


def _anchor_overlap(asset: MediaAsset, anchor_terms: set[str]) -> int:
    if not anchor_terms:
        return 0
    corpus_terms = _query_keywords(f"{asset.title or ''} {asset.page_url or ''}")
    return len(corpus_terms & anchor_terms)


def _slide_has_resolved_media(slide: Slide) -> bool:
    return any(bool(slot.resolved_url) for slot in slide.visual_slots)


def _image_coverage(slides: list[Slide]) -> float:
    if not slides:
        return 1.0
    resolved = sum(1 for slide in slides if _slide_has_resolved_media(slide))
    return resolved / len(slides)


class DeckService:
    """Orchestrates the full deck creation pipeline."""

    def __init__(self, repo: Repository) -> None:
        self._repo = repo
        self._planner = PlannerService(repo)
        self._renderer = DeckRenderer()
        self._media = MediaSearchService()
        self._media_target_slot_ms = 2000

    async def create_deck(self, request: DeckCreateRequest) -> DeckArtifact:
        """Full pipeline: snapshot -> plan -> media -> render -> save."""
        snapshot_file = research_dir(request.snapshot_id) / "snapshot.json"
        if not snapshot_file.exists():
            raise ValueError(f"Snapshot '{request.snapshot_id}' not found on disk")

        snapshot = ResearchSnapshot.model_validate_json(snapshot_file.read_text(encoding="utf-8"))

        await progress_manager.broadcast(
            "deck_progress",
            {
                "snapshot_id": request.snapshot_id,
                "stage": "planning",
                "progress": 0.2,
            },
        )

        plan = await self._planner.plan_from_snapshot(snapshot, request)

        await progress_manager.broadcast(
            "deck_progress",
            {
                "snapshot_id": request.snapshot_id,
                "stage": "media",
                "progress": 0.5,
            },
        )
        await self._resolve_media(plan, snapshot)

        await progress_manager.broadcast(
            "deck_progress",
            {
                "snapshot_id": request.snapshot_id,
                "stage": "rendering",
                "progress": 0.8,
            },
        )

        output_dir = deck_dir(plan.id)
        html_path = output_dir / "preview.html"
        self._renderer.render(plan, html_path)

        deck_row = DeckArtifactRow(
            id=generate_id("deck"),
            plan_id=plan.id,
            snapshot_id=request.snapshot_id,
            status="ready",
            preview_html_path=f"decks/{plan.id}/preview.html",
        )
        await self._repo.create_deck(deck_row)

        await progress_manager.broadcast(
            "deck_progress",
            {
                "snapshot_id": request.snapshot_id,
                "stage": "done",
                "progress": 1.0,
                "deck_id": deck_row.id,
            },
        )

        logger.info("deck_created", deck_id=deck_row.id, plan_id=plan.id, slides=len(plan.slides))

        return DeckArtifact(
            id=deck_row.id,
            plan_id=plan.id,
            snapshot_id=request.snapshot_id,
            status="ready",
            preview_html_path=str(html_path),
        )

    async def _resolve_media(self, plan: SlidePlan, snapshot: ResearchSnapshot) -> None:
        if plan.visual_density == "none":
            logger.info("media_resolution_skipped", reason="visual_density_none")
            return

        query_cache: dict[str, list[MediaAsset]] = {}
        topic_title = snapshot.title or ""
        topic_summary = snapshot.summary or ""

        eligible_slides = [slide for slide in plan.slides if slide.type not in {"title", "bibliography"}]
        if not eligible_slides:
            logger.info("media_resolution_summary", coverage=1.0, resolved=0, unresolved=0, eligible=0)
            return

        target_images = min(len(eligible_slides), max(len(plan.slides) - _IMAGE_TARGET_GAP, 0))
        if target_images <= 0:
            logger.info(
                "media_resolution_summary",
                coverage=0.0,
                resolved=0,
                unresolved=len(eligible_slides),
                eligible=len(eligible_slides),
                target_images=0,
                engine_used="topic_pool",
            )
            return

        topic_queries = _topic_media_queries(
            topic_title,
            topic_summary=topic_summary,
        )
        if not topic_queries:
            topic_queries = [_fallback_slide_query(topic_title, topic_title)]

        topic_terms = _query_keywords(f"{topic_title} {topic_summary}")
        pool: list[tuple[MediaAsset, float, str]] = []
        seen_assets: set[str] = set()
        query_calls = 0

        for rank, query in enumerate(topic_queries[:_TOPIC_QUERY_BUDGET]):
            logger.info("media_topic_query_candidate_ranked", rank=rank, query=query)

            assets = query_cache.get(query)
            if assets is None:
                try:
                    assets = await self._media.search(query, limit=_TOPIC_RESULTS_PER_QUERY)
                except Exception as e:
                    logger.warning("media_resolve_failed", query=query, error=str(e), engine_used="topic_pool")
                    assets = []
                query_cache[query] = assets
                query_calls += 1

            for asset in assets:
                key = _asset_identity_key(asset)
                if key in seen_assets:
                    continue
                seen_assets.add(key)
                score = _media_asset_score(asset, query_terms=topic_terms)
                pool.append((asset, score, query))

            if len(pool) >= target_images * 3:
                break

        pool.sort(key=lambda item: item[1], reverse=True)
        slides_in_order = sorted(eligible_slides, key=lambda slide: slide.order)
        target_slides = slides_in_order[:target_images]

        for slide in target_slides:
            if _slide_has_resolved_media(slide):
                continue
            if not slide.visual_slots:
                slide.visual_slots.append(VisualSlot(query=_simplify_media_query(topic_title), placement="support"))
            slot = slide.visual_slots[0]
            if slot.resolved_url:
                continue
            if not pool:
                break

            slide_terms = _query_keywords(f"{slide.title} {' '.join(slide.bullets[:2])} {topic_title}")
            best_idx = -1
            best_score = float("-inf")
            best_asset: MediaAsset | None = None
            best_query = slot.query or topic_title

            for idx, (asset, topic_score, source_query) in enumerate(pool):
                slide_score = _media_asset_score(asset, query_terms=slide_terms)
                combined_score = (topic_score * 0.7) + (slide_score * 0.3)
                if combined_score > best_score:
                    best_idx = idx
                    best_score = combined_score
                    best_asset = asset
                    best_query = source_query

            if best_idx < 0 or best_asset is None:
                continue

            pool.pop(best_idx)
            slot.query = best_query
            slot.resolved_url = best_asset.thumb_url or best_asset.source_url
            slot.resolved_asset_id = best_asset.id
            slot.attribution = best_asset.attribution_text
            logger.info(
                "slide_media_selected",
                slide_id=slide.id,
                slide_title=slide.title,
                query=best_query,
                score=round(best_score, 3),
                strict=True,
                engine_used="topic_pool",
            )

        final_unresolved = [slide for slide in eligible_slides if not _slide_has_resolved_media(slide)]
        final_coverage = _image_coverage(eligible_slides)
        target_resolved = sum(1 for slide in target_slides if _slide_has_resolved_media(slide))
        target_coverage = target_resolved / target_images if target_images else 1.0
        logger.info(
            "media_resolution_summary",
            coverage=round(final_coverage, 3),
            resolved=len(eligible_slides) - len(final_unresolved),
            unresolved=len(final_unresolved),
            eligible=len(eligible_slides),
            target_images=target_images,
            target_resolved=target_resolved,
            target_coverage=round(target_coverage, 3),
            query_calls=query_calls,
            engine_used="topic_pool",
        )

    async def _resolve_slide_media(
        self,
        *,
        slide: Slide,
        query_cache: dict[str, list[MediaAsset]],
        topic_title: str,
        strict: bool,
    ) -> None:
        if not slide.visual_slots:
            slide.visual_slots.append(
                VisualSlot(query=_fallback_slide_query(slide.title, topic_title), placement="support")
            )

        threshold = _STRICT_RELEVANCE_THRESHOLD if strict else _RELAXED_RELEVANCE_THRESHOLD
        max_slots = 2 if slide.type == "media" else 1

        for slot in slide.visual_slots[:max_slots]:
            if slot.resolved_url:
                continue

            started = time.perf_counter()
            base_query = slot.query.strip() if slot.query else _fallback_slide_query(slide.title, topic_title)
            result = await self._select_slot_asset_legacy(
                slide=slide,
                base_query=base_query,
                query_cache=query_cache,
                topic_title=topic_title,
                strict=strict,
                threshold=threshold,
            )

            if result.chosen_asset and result.chosen_score >= threshold:
                slot.query = result.chosen_query
                slot.resolved_url = result.chosen_asset.thumb_url or result.chosen_asset.source_url
                slot.resolved_asset_id = result.chosen_asset.id
                slot.attribution = result.chosen_asset.attribution_text
                logger.info(
                    "slide_media_selected",
                    slide_id=slide.id,
                    slide_title=slide.title,
                    query=result.chosen_query,
                    score=round(result.chosen_score, 3),
                    strict=strict,
                    engine_used="legacy",
                )
            elif (not strict) and result.chosen_asset:
                anchor_terms = _query_keywords(f"{slide.title} {' '.join(slide.bullets[:2])} {topic_title}")
                if _anchor_overlap(result.chosen_asset, anchor_terms) >= 1:
                    slot.query = result.chosen_query
                    slot.resolved_url = result.chosen_asset.thumb_url or result.chosen_asset.source_url
                    slot.resolved_asset_id = result.chosen_asset.id
                    slot.attribution = result.chosen_asset.attribution_text
                    logger.info(
                        "slide_media_selected_relaxed",
                        slide_id=slide.id,
                        slide_title=slide.title,
                        query=result.chosen_query,
                        score=round(result.chosen_score, 3),
                    )

            slot_ms = int((time.perf_counter() - started) * 1000)
            logger.info(
                "media_slot_perf",
                slide_id=slide.id,
                slide_title=slide.title,
                slot_id=slot.id,
                strict=strict,
                engine_used="legacy",
                slot_ms=slot_ms,
                query_calls=result.query_calls,
                target_ms=self._media_target_slot_ms,
            )

    async def _select_slot_asset_legacy(
        self,
        *,
        slide: Slide,
        base_query: str,
        query_cache: dict[str, list[MediaAsset]],
        topic_title: str,
        strict: bool,
        threshold: float,
    ) -> _SlotSelectionResult:
        chosen_asset: MediaAsset | None = None
        chosen_query = base_query
        chosen_score = float("-inf")
        query_calls = 0

        candidate_queries = _candidate_media_queries(
            base_query,
            slide_title=slide.title,
            topic_title=topic_title,
            bullets=slide.bullets,
            speaker_notes=slide.speaker_notes,
            broad=not strict,
        )

        for idx, query in enumerate(candidate_queries):
            logger.info(
                "media_query_candidate_ranked",
                slide_id=slide.id,
                slide_title=slide.title,
                strict=strict,
                rank=idx,
                query=query,
            )

            assets = query_cache.get(query)
            if assets is None:
                try:
                    assets = await self._media.search(query, limit=5)
                except Exception as e:
                    logger.warning("media_resolve_failed", query=query, error=str(e), engine_used="legacy")
                    assets = []
                query_cache[query] = assets
                query_calls += 1

            if not assets:
                continue

            query_terms = _query_keywords(f"{query} {slide.title}")
            selected, score = _select_best_media_asset_with_score(assets, query_terms=query_terms)
            if not selected:
                continue

            if score > chosen_score:
                chosen_asset = selected
                chosen_query = query
                chosen_score = score

            if score >= threshold:
                break

        return _SlotSelectionResult(
            chosen_asset=chosen_asset,
            chosen_query=chosen_query,
            chosen_score=chosen_score,
            query_calls=query_calls,
        )
