"use client";

import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useState, useEffect, Suspense } from "react";
import {
    GripVertical,
    Eye,
    Palette,
    ArrowLeft,
    Loader2,
    Rocket,
} from "lucide-react";
import { apiHelpers, type ThemeInfo } from "@/lib/api";
import { useSettingsStore } from "@/stores/settingsStore";

interface SlideCard {
    id: string;
    type: string;
    title: string;
    bullets: string[];
}

interface SnapshotSection {
    heading: string;
    summaryBullets: string[];
    claims?: { text: string }[];
    keyDates?: string[];
}

interface SnapshotData {
    id: string;
    title: string;
    summary: string;
    sections: SnapshotSection[];
    citations?: { url: string; title: string; publisher?: string }[];
}

const THEME_SWATCHES: Record<string, [string, string, string]> = {
    "minimal-classic": ["#1A1A2E", "#2F81F7", "#FFFFFF"],
    "obsidian": ["#070E1D", "#4D82FF", "#DFE8F7"],
    "frost": ["#EEF3FC", "#2E75E8", "#213042"],
    "ember": ["#1A1414", "#FF7A2F", "#F2E7DF"],
    "forest": ["#0E1A14", "#3FBF7F", "#E6F2EA"],
    "ocean": ["#091C2B", "#2FB8E8", "#E3EEF8"],
};

function swatchForTheme(id: string): [string, string, string] {
    return THEME_SWATCHES[id] ?? ["#121826", "#5B9CF7", "#D7E3FF"];
}

function DeckPlannerContent() {
    const searchParams = useSearchParams();
    const router = useRouter();
    const snapshotRunId = searchParams.get("snapshot");
    const themeFromQuery = searchParams.get("theme");
    const defaultTheme = useSettingsStore((s) => s.defaultTheme);

    const [slides, setSlides] = useState<SlideCard[]>([]);
    const [deckTitle, setDeckTitle] = useState("Slide Planner");
    const [loading, setLoading] = useState(!!snapshotRunId);
    const [error, setError] = useState("");
    const [snapshotId, setSnapshotId] = useState<string | null>(null);
    const [generating, setGenerating] = useState(false);
    const [generatedDeckId, setGeneratedDeckId] = useState<string | null>(null);
    const [themes, setThemes] = useState<ThemeInfo[]>([]);
    const [selectedTheme, setSelectedTheme] = useState(themeFromQuery ?? defaultTheme);

    useEffect(() => {
        let mounted = true;
        async function loadThemes() {
            try {
                const available = await apiHelpers.themes();
                if (!mounted) return;

                const fallback = available.length > 0
                    ? available
                    : [{ id: "minimal-classic", name: "Minimal Classic" }];
                setThemes(fallback);

                const initialPreference = themeFromQuery ?? defaultTheme;
                setSelectedTheme((prev) => {
                    if (fallback.some((t) => t.id === prev)) return prev;
                    if (fallback.some((t) => t.id === initialPreference)) return initialPreference;
                    return fallback[0].id;
                });
            } catch {
                if (!mounted) return;
                const fallback = [{ id: "minimal-classic", name: "Minimal Classic" }];
                setThemes(fallback);
                setSelectedTheme((prev) => (prev || "minimal-classic"));
            }
        }
        loadThemes();
        return () => {
            mounted = false;
        };
    }, [defaultTheme, themeFromQuery]);

    useEffect(() => {
        if (!snapshotRunId) return;

        async function loadSnapshot() {
            try {
                // 1. Get the research run to find snapshot ID
                const run = await apiHelpers.getResearch(snapshotRunId!);
                if (run.status !== "done" || !run.snapshot_id) {
                    setError("Research is not complete yet.");
                    setLoading(false);
                    return;
                }

                setSnapshotId(run.snapshot_id);

                // 2. Fetch the full snapshot data
                const snapshot = (await apiHelpers.getSnapshot(snapshotRunId!)) as SnapshotData;

                // 3. Convert sections → slides
                const generated: SlideCard[] = [];

                // Title slide
                generated.push({
                    id: "slide-title",
                    type: "title",
                    title: snapshot.title,
                    bullets: [snapshot.summary],
                });

                // Content slides from sections
                snapshot.sections.forEach((section, i) => {
                    generated.push({
                        id: `slide-${i + 1}`,
                        type: "content",
                        title: section.heading,
                        bullets: section.summaryBullets || [],
                    });
                });

                // Bibliography slide
                if (snapshot.citations && snapshot.citations.length > 0) {
                    generated.push({
                        id: "slide-bib",
                        type: "bibliography",
                        title: "References",
                        bullets: snapshot.citations.slice(0, 8).map(
                            (c, i) => `[${i + 1}] ${c.title}${c.publisher ? ` — ${c.publisher}` : ""}`
                        ),
                    });
                }

                setDeckTitle(snapshot.title);
                setSlides(generated);
            } catch (err) {
                setError(err instanceof Error ? err.message : "Failed to load research data");
            } finally {
                setLoading(false);
            }
        }

        loadSnapshot();
    }, [snapshotRunId]);

    const handleGenerateDeck = async () => {
        if (!snapshotId) return;
        setGenerating(true);
        try {
            const requestedMaxSlides = Math.max(12, Math.min(30, slides.length + 2));
            const deck = await apiHelpers.createDeck({
                snapshot_id: snapshotId,
                theme_id: selectedTheme,
                max_slides: requestedMaxSlides,
            });
            setGeneratedDeckId(deck.id);
            // Navigate to the preview with the real deck ID
            router.push(`/decks/${deck.id}/preview`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to generate deck");
            setGenerating(false);
        }
    };

    if (loading) {
        return (
            <div style={{ paddingTop: 80, textAlign: "center" }}>
                <Loader2
                    size={32}
                    className="animate-spin"
                    style={{ color: "var(--accent)", margin: "0 auto 16px" }}
                />
                <p style={{ fontSize: 14, color: "var(--text-secondary)" }}>
                    Loading research snapshot…
                </p>
            </div>
        );
    }

    if (error) {
        return (
            <div style={{ paddingTop: 80, textAlign: "center" }}>
                <p style={{ color: "var(--error)", marginBottom: 8 }}>{error}</p>
                <Link href="/research">
                    <button className="btn btn-secondary">Back to Research</button>
                </Link>
            </div>
        );
    }

    // Fallback if no snapshot was provided
    if (slides.length === 0 && !snapshotRunId) {
        return (
            <div style={{ paddingTop: 80, textAlign: "center" }}>
                <p style={{ color: "var(--text-secondary)", marginBottom: 8 }}>
                    No research snapshot found. Start by researching a topic.
                </p>
                <Link href="/research">
                    <button className="btn btn-primary">Start Research</button>
                </Link>
            </div>
        );
    }

    return (
        <div style={{ paddingTop: 16 }}>
            {/* Header */}
            <div
                style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    marginBottom: 24,
                }}
            >
                <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <Link href="/decks">
                        <button className="btn btn-ghost btn-icon">
                            <ArrowLeft size={16} />
                        </button>
                    </Link>
                    <div>
                        <h1 style={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.02em" }}>
                            {deckTitle}
                        </h1>
                        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                            {slides.length} slides
                        </span>
                    </div>
                </div>

                <div style={{ display: "flex", gap: 8 }}>
                    <span
                        className="badge badge-info"
                        style={{
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 6,
                            padding: "4px 10px",
                        }}
                    >
                        <Palette size={13} />
                        {themes.find((t) => t.id === selectedTheme)?.name ?? "Theme"}
                    </span>
                    {generatedDeckId ? (
                        <Link href={`/decks/${generatedDeckId}/preview`}>
                            <button className="btn btn-secondary btn-sm">
                                <Eye size={14} />
                                Preview
                            </button>
                        </Link>
                    ) : (
                        <button
                            className="btn btn-primary btn-sm"
                            onClick={handleGenerateDeck}
                            disabled={generating || !snapshotId}
                        >
                            {generating ? (
                                <>
                                    <Loader2 size={14} className="animate-spin" />
                                    Generating…
                                </>
                            ) : (
                                <>
                                    <Rocket size={14} />
                                    Generate Deck
                                </>
                            )}
                        </button>
                    )}
                </div>
            </div>

            <div
                className="card"
                style={{
                    marginBottom: 16,
                    padding: 14,
                    background: "var(--bg-secondary)",
                }}
            >
                <div
                    style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 6,
                        marginBottom: 10,
                    }}
                >
                    <Palette size={14} style={{ color: "var(--text-muted)" }} />
                    <span style={{ fontSize: 12, fontWeight: 600, color: "var(--text-secondary)" }}>
                        Slide Theme
                    </span>
                </div>
                <div
                    style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(auto-fit, minmax(110px, 1fr))",
                        gap: 8,
                    }}
                >
                    {themes.map((theme) => {
                        const [bg, accent, text] = swatchForTheme(theme.id);
                        const selected = theme.id === selectedTheme;
                        return (
                            <button
                                key={theme.id}
                                onClick={() => setSelectedTheme(theme.id)}
                                className="btn"
                                style={{
                                    display: "flex",
                                    flexDirection: "column",
                                    alignItems: "stretch",
                                    gap: 7,
                                    height: 78,
                                    padding: 8,
                                    border: selected
                                        ? "1px solid var(--accent)"
                                        : "1px solid var(--border)",
                                    background: selected
                                        ? "var(--accent-subtle)"
                                        : "var(--bg-primary)",
                                    borderRadius: "var(--radius-md)",
                                }}
                            >
                                <div
                                    style={{
                                        display: "grid",
                                        gridTemplateColumns: "1fr 1fr 1fr",
                                        gap: 4,
                                    }}
                                >
                                    <span style={{ height: 14, borderRadius: 4, background: bg }} />
                                    <span style={{ height: 14, borderRadius: 4, background: accent }} />
                                    <span
                                        style={{
                                            height: 14,
                                            borderRadius: 4,
                                            background: text,
                                            border: "1px solid var(--swatch-neutral-border)",
                                        }}
                                    />
                                </div>
                                <span style={{ fontSize: 11, fontWeight: 600, color: "var(--text-secondary)" }}>
                                    {theme.name}
                                </span>
                            </button>
                        );
                    })}
                </div>
            </div>

            {/* Generating overlay */}
            {generating && (
                <div
                    className="card"
                    style={{
                        padding: 32,
                        textAlign: "center",
                        marginBottom: 16,
                        background: "var(--accent-subtle)",
                        border: "1px solid var(--accent)",
                    }}
                >
                    <Loader2
                        size={28}
                        className="animate-spin"
                        style={{ color: "var(--accent)", margin: "0 auto 12px" }}
                    />
                    <p style={{ fontSize: 14, fontWeight: 600 }}>
                        Generating your deck…
                    </p>
                    <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                        Planning slides, fetching media, and rendering HTML preview.
                    </p>
                </div>
            )}

            {/* Slide Outline */}
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {slides.map((slide, i) => (
                    <div
                        key={slide.id}
                        className="card"
                        style={{
                            padding: 16,
                            display: "flex",
                            gap: 12,
                            alignItems: "flex-start",
                        }}
                    >
                        {/* Drag Handle */}
                        <div
                            style={{
                                color: "var(--text-muted)",
                                paddingTop: 2,
                                cursor: "grab",
                            }}
                        >
                            <GripVertical size={16} />
                        </div>

                        {/* Slide Index */}
                        <div
                            style={{
                                width: 32,
                                height: 32,
                                borderRadius: "var(--radius-md)",
                                background: "var(--bg-tertiary)",
                                display: "flex",
                                alignItems: "center",
                                justifyContent: "center",
                                fontSize: 13,
                                fontWeight: 600,
                                color: "var(--text-secondary)",
                                flexShrink: 0,
                            }}
                        >
                            {String(i + 1).padStart(2, "0")}
                        </div>

                        {/* Slide Content */}
                        <div style={{ flex: 1, minWidth: 0 }}>
                            <div
                                style={{
                                    display: "flex",
                                    alignItems: "center",
                                    gap: 8,
                                    marginBottom: 6,
                                }}
                            >
                                <span className={`badge badge-${slide.type === "title" ? "info" : slide.type === "bibliography" ? "neutral" : "success"}`}>
                                    {slide.type}
                                </span>
                                <span style={{ fontSize: 14, fontWeight: 600 }}>{slide.title}</span>
                            </div>

                            <ul
                                style={{
                                    listStyle: "disc",
                                    paddingLeft: 20,
                                    fontSize: 13,
                                    color: "var(--text-secondary)",
                                }}
                            >
                                {slide.bullets.map((b, j) => (
                                    <li key={j}>{b}</li>
                                ))}
                            </ul>
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}

export default function DeckPlannerPage() {
    return (
        <Suspense fallback={
            <div style={{ paddingTop: 80, textAlign: "center" }}>
                <Loader2
                    size={32}
                    className="animate-spin"
                    style={{ color: "var(--accent)", margin: "0 auto 16px" }}
                />
                <p style={{ fontSize: 14, color: "var(--text-secondary)" }}>Loading…</p>
            </div>
        }>
            <DeckPlannerContent />
        </Suspense>
    );
}
