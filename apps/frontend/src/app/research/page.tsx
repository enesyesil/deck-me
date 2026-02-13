"use client";

import { useState, useCallback, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
    FlaskConical,
    Loader2,
    CheckCircle2,
    AlertCircle,
    ArrowRight,
    ChevronDown,
    ChevronUp,
    Zap,
    BookOpen,
    GraduationCap,
} from "lucide-react";
import { ApiError, apiHelpers, type ThemeInfo } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import { useSettingsStore } from "@/stores/settingsStore";
import { useWebSocket } from "@/hooks/useWebSocket";
import ThemedLogo from "@/components/ThemedLogo";

type Stage = "form" | "running" | "done" | "error";
type TimelineItem = {
    id: string;
    agent: string;
    eventKind: string;
    message: string;
    timestamp: string;
    iteration?: number;
    qualityScore?: number | null;
};

const DEPTH_OPTIONS = [
    {
        value: "quick",
        label: "Brief",
        hint: "5 slides · fast",
        icon: Zap,
    },
    {
        value: "standard",
        label: "Standard",
        hint: "8 slides · balanced",
        icon: BookOpen,
    },
    {
        value: "deep",
        label: "Deep",
        hint: "12+ slides · agentic",
        icon: GraduationCap,
    },
] as const;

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

function formatRunError(err: unknown): string {
    if (typeof err === "string") return err;
    if (err && typeof err === "object") {
        const maybe = err as { code?: unknown; message?: unknown };
        const code = typeof maybe.code === "string" ? maybe.code : "";
        const message = typeof maybe.message === "string" ? maybe.message : "";
        if (code && message) return `${code}: ${message}`;
        if (message) return message;
        if (code) return code;
    }
    return "Research failed";
}

function mapIterationsToTimeline(
    rows: Array<{
        id: string;
        agent: string;
        created_at: string;
        content: unknown;
    }>
): TimelineItem[] {
    return rows.flatMap((row) => {
        const content = row.content as { [key: string]: unknown } | undefined;
        if (!content || typeof content !== "object") return [];
        const message = content.message;
        if (typeof message !== "string" || !message) return [];
        return [{
            id: row.id,
            agent: typeof content.agent === "string" ? content.agent : row.agent,
            eventKind:
                typeof content.event_kind === "string"
                    ? content.event_kind
                    : "status",
            message,
            timestamp:
                typeof content.timestamp === "string"
                    ? content.timestamp
                    : row.created_at,
            iteration:
                typeof content.iteration === "number"
                    ? content.iteration
                    : undefined,
            qualityScore:
                typeof content.quality_score === "number"
                    ? content.quality_score
                    : null,
        }];
    });
}

export default function ResearchPage() {
    const router = useRouter();
    const searchParams = useSearchParams();
    const setActiveResearch = useAppStore((s) => s.setActiveResearch);
    const defaultTheme = useSettingsStore((s) => s.defaultTheme);
    const { on } = useWebSocket();

    const initialRunId = searchParams.get("run");

    // Form state
    const [topic, setTopic] = useState("");
    const [audience, setAudience] = useState("general");
    const [tone, setTone] = useState("neutral");
    const [depth, setDepth] = useState("standard");
    const [themes, setThemes] = useState<ThemeInfo[]>([]);
    const [slideTheme, setSlideTheme] = useState(defaultTheme);
    const [showAdvanced, setShowAdvanced] = useState(false);

    // Run state
    const [stage, setStage] = useState<Stage>(initialRunId ? "running" : "form");
    const [runId, setRunId] = useState<string | null>(initialRunId);
    const [progress, setProgress] = useState(0);
    const [progressMsg, setProgressMsg] = useState(
        initialRunId ? "Reattaching to existing research run..." : ""
    );
    const [errorMsg, setErrorMsg] = useState("");
    const [elapsed, setElapsed] = useState(0);
    const [timeline, setTimeline] = useState<TimelineItem[]>([]);
    const [runMeta, setRunMeta] = useState<{
        mode?: "single_pass" | "agentic";
        iterations_completed?: number | null;
        quality_score?: number | null;
        threshold_met?: boolean | null;
    }>({});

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
                setSlideTheme((prev) => {
                    if (fallback.some((t) => t.id === prev)) return prev;
                    if (fallback.some((t) => t.id === defaultTheme)) return defaultTheme;
                    return fallback[0].id;
                });
            } catch {
                if (!mounted) return;
                setThemes([{ id: "minimal-classic", name: "Minimal Classic" }]);
                setSlideTheme((prev) => prev || "minimal-classic");
            }
        }
        loadThemes();
        return () => {
            mounted = false;
        };
    }, [defaultTheme]);

    const hydrateTimeline = useCallback(async (currentRunId: string) => {
        try {
            const rows = await apiHelpers.getResearchIterations(currentRunId);
            const timelineRows = mapIterationsToTimeline(rows);
            if (timelineRows.length > 0) {
                setTimeline(timelineRows.slice(-40));
            }
        } catch {
            // Timeline is best-effort.
        }
    }, []);

    const hydrateRun = useCallback(
        async (currentRunId: string) => {
            const run = await apiHelpers.getResearch(currentRunId);
            setRunMeta({
                mode: run.mode,
                iterations_completed: run.iterations_completed ?? null,
                quality_score: run.quality_score ?? null,
                threshold_met: run.threshold_met ?? null,
            });

            if (run.mode === "agentic") {
                await hydrateTimeline(currentRunId);
            }

            if (run.status === "done") {
                setStage("done");
                setProgress(100);
                setProgressMsg("Research run complete.");
                return;
            }

            if (run.status === "error") {
                setStage("error");
                setErrorMsg(formatRunError(run.error));
                return;
            }

            setStage("running");
            if (!progressMsg) {
                setProgressMsg("Resuming research run...");
            }
        },
        [hydrateTimeline, progressMsg]
    );

    // Timer for elapsed
    useEffect(() => {
        if (stage !== "running") return;
        const start = Date.now();
        const timer = setInterval(() => {
            setElapsed(Math.floor((Date.now() - start) / 1000));
        }, 1000);
        return () => clearInterval(timer);
    }, [stage]);

    // Listen for WebSocket progress
    useEffect(() => {
        if (!runId) return;
        const unsub = on("research_progress", (msg) => {
            const msgRunId = (msg.run_id as string | undefined) ?? (msg.id as string | undefined);
            if (msgRunId !== runId) return;

            const progressValue = Number(msg.progress ?? 0);
            if (!Number.isNaN(progressValue)) {
                setProgress(progressValue * 100);
            }

            const message = (msg.message as string | undefined) ?? (msg.stage as string | undefined) ?? "";
            setProgressMsg(message);

            if (message) {
                setTimeline((prev) => {
                    const next = [
                        ...prev,
                        {
                            id: `${Date.now()}-${Math.random()}`,
                            agent: (msg.agent as string | undefined) ?? "system",
                            eventKind: (msg.event_kind as string | undefined) ?? "status",
                            message,
                            timestamp: (msg.timestamp as string | undefined) ?? new Date().toISOString(),
                            iteration: typeof msg.iteration === "number" ? msg.iteration : undefined,
                            qualityScore: typeof msg.quality_score === "number" ? msg.quality_score : null,
                        },
                    ];
                    return next.slice(-40);
                });
            }
        });
        return unsub;
    }, [runId, on]);

    // Poll for completion
    useEffect(() => {
        if (!runId || stage !== "running") return;
        const poll = setInterval(async () => {
            try {
                await hydrateRun(runId);
            } catch (err) {
                if (err instanceof ApiError && err.code === "NOT_FOUND") {
                    setStage("error");
                    setErrorMsg("Research run not found. It may have expired or been deleted.");
                    return;
                }
            }
        }, 2000);
        return () => clearInterval(poll);
    }, [hydrateRun, runId, stage]);

    const handleSubmit = useCallback(async () => {
        if (topic.trim().length < 5) return;
        setStage("running");
        setProgress(0);
        setProgressMsg("Starting research...");
        setTimeline([]);
        setRunMeta({});
        setErrorMsg("");
        setElapsed(0);

        try {
            const result = await apiHelpers.createResearch({
                topic: topic.trim(),
                audience,
                tone,
                depth,
            });
            setRunId(result.id);
            setActiveResearch(result.id);
            router.replace(`/research?run=${result.id}`);
        } catch (err) {
            setStage("error");
            setErrorMsg(err instanceof Error ? err.message : "Failed to start research");
        }
    }, [topic, audience, tone, depth, router, setActiveResearch]);

    const formatTime = (s: number) =>
        `${Math.floor(s / 60)}m ${(s % 60).toString().padStart(2, "0")}s`;
    const topicPreview = topic.length > 180 ? `${topic.slice(0, 180)}...` : topic;

    return (
        <div style={{ paddingTop: 24 }}>
            {stage !== "form" && (
                <div style={{ marginBottom: 28 }}>
                    <h1
                        style={{
                            fontSize: 24,
                            fontWeight: 700,
                            letterSpacing: "-0.03em",
                            marginBottom: 4,
                        }}
                    >
                        Research
                    </h1>
                    <p style={{ fontSize: 14, color: "var(--text-secondary)" }}>
                        Enter a topic and let AI gather comprehensive research for your presentation.
                    </p>
                </div>
            )}

            {/* ─── Form Stage ─── */}
            {stage === "form" && (
                <div
                    style={{
                        maxWidth: 760,
                        margin: "0 auto",
                        border: "1px solid var(--deck-hero-border)",
                        padding: 28,
                        position: "relative",
                        overflow: "hidden",
                        background: "var(--deck-hero-bg)",
                        boxShadow: "var(--deck-hero-shadow)",
                    }}
                >
                    <div style={{ position: "relative", zIndex: 1 }}>
                        <div style={{ textAlign: "center", marginBottom: 24 }}>
                            <ThemedLogo
                                lightSrc="/logo.png"
                                darkSrc="/logo-white.png"
                                alt="Deck-Me"
                                width={744}
                                height={549}
                                style={{
                                    width: "auto",
                                    height: 178,
                                    margin: "0 auto 14px",
                                    filter: "var(--deck-hero-logo-shadow)",
                                }}
                            />
                            <p style={{ fontSize: 16, color: "var(--deck-hero-text)" }}>
                                Type a topic. Get a polished slide deck.
                            </p>
                        </div>

                        <div style={{ marginBottom: 18 }}>
                            <label
                                className="label"
                                style={{ color: "var(--deck-hero-title)", marginBottom: 8 }}
                            >
                                Topic
                            </label>
                            <textarea
                                className="input textarea"
                                placeholder="e.g. The Future of Quantum Computing"
                                value={topic}
                                onChange={(e) => setTopic(e.target.value)}
                                style={{
                                    minHeight: 88,
                                    background: "var(--deck-hero-input-bg)",
                                    borderColor: "var(--deck-hero-input-border)",
                                    color: "var(--deck-hero-input-text)",
                                }}
                            />
                            <div
                                style={{
                                    fontSize: 11,
                                    color: topic.length >= 5
                                        ? "var(--deck-hero-text)"
                                        : "var(--warning)",
                                    marginTop: 4,
                                }}
                            >
                                {topic.length}/5 minimum characters
                            </div>
                        </div>

                        <div style={{ marginBottom: 16 }}>
                            <label
                                className="label"
                                style={{ color: "var(--deck-hero-title)", marginBottom: 8 }}
                            >
                                Research Depth
                            </label>
                            <div
                                style={{
                                    display: "grid",
                                    gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
                                    gap: 10,
                                }}
                            >
                                {DEPTH_OPTIONS.map((option) => {
                                    const Icon = option.icon;
                                    const selected = depth === option.value;
                                    return (
                                        <button
                                            key={option.value}
                                            className="btn"
                                            onClick={() => setDepth(option.value)}
                                            style={{
                                                height: 90,
                                                display: "flex",
                                                flexDirection: "column",
                                                gap: 6,
                                                borderRadius: "var(--radius-md)",
                                                border: selected
                                                    ? "1px solid var(--deck-hero-selected-border)"
                                                    : "1px solid var(--deck-hero-card-border)",
                                                background: selected
                                                    ? "var(--deck-hero-selected-bg)"
                                                    : "var(--deck-hero-card-bg)",
                                                color: "var(--deck-hero-input-text)",
                                            }}
                                        >
                                            <Icon size={16} />
                                            <span style={{ fontSize: 13, fontWeight: 600 }}>
                                                {option.label}
                                            </span>
                                            <span style={{ fontSize: 11, opacity: 0.85 }}>
                                                {option.hint}
                                            </span>
                                        </button>
                                    );
                                })}
                            </div>
                        </div>

                        <div style={{ marginBottom: 16 }}>
                            <label
                                className="label"
                                style={{ color: "var(--deck-hero-title)", marginBottom: 8 }}
                            >
                                Slide Theme
                            </label>
                            <div
                                style={{
                                    display: "grid",
                                    gridTemplateColumns: "repeat(auto-fit, minmax(116px, 1fr))",
                                    gap: 8,
                                }}
                            >
                                {(themes.length > 0
                                    ? themes
                                    : [{ id: "minimal-classic", name: "Minimal Classic" }]
                                ).map((theme) => {
                                    const [bg, accent, text] = swatchForTheme(theme.id);
                                    const selected = slideTheme === theme.id;
                                    return (
                                        <button
                                            key={theme.id}
                                            className="btn"
                                            onClick={() => setSlideTheme(theme.id)}
                                            style={{
                                                display: "flex",
                                                flexDirection: "column",
                                                alignItems: "stretch",
                                                gap: 6,
                                                padding: 8,
                                                height: 76,
                                                borderRadius: "var(--radius-md)",
                                                border: selected
                                                    ? "1px solid var(--deck-hero-selected-border)"
                                                    : "1px solid var(--deck-hero-card-border)",
                                                background: selected
                                                    ? "var(--deck-hero-selected-bg)"
                                                    : "var(--deck-hero-card-bg)",
                                                color: "var(--deck-hero-input-text)",
                                            }}
                                        >
                                            <div
                                                style={{
                                                    display: "grid",
                                                    gridTemplateColumns: "1fr 1fr 1fr",
                                                    gap: 4,
                                                }}
                                            >
                                                <span style={{ height: 13, borderRadius: 4, background: bg }} />
                                                <span style={{ height: 13, borderRadius: 4, background: accent }} />
                                                    <span
                                                        style={{
                                                            height: 13,
                                                            borderRadius: 4,
                                                            background: text,
                                                            border: "1px solid var(--swatch-neutral-border)",
                                                        }}
                                                    />
                                            </div>
                                            <span style={{ fontSize: 11, fontWeight: 600 }}>
                                                {theme.name}
                                            </span>
                                        </button>
                                    );
                                })}
                            </div>
                        </div>

                        <button
                            className="btn btn-ghost"
                            style={{ marginBottom: 12, fontSize: 13, color: "var(--deck-hero-text)" }}
                            onClick={() => setShowAdvanced(!showAdvanced)}
                        >
                            {showAdvanced ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                            Advanced Options
                        </button>

                        {showAdvanced && (
                            <div
                                className="card"
                                style={{
                                    marginBottom: 16,
                                    padding: 14,
                                    background: "var(--deck-hero-card-bg)",
                                    borderColor: "var(--deck-hero-card-border)",
                                }}
                            >
                                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                                    <div>
                                        <label className="label" style={{ color: "var(--deck-hero-title)" }}>
                                            Audience
                                        </label>
                                        <select
                                            className="input"
                                            value={audience}
                                            onChange={(e) => setAudience(e.target.value)}
                                            style={{
                                                background: "var(--deck-hero-input-bg)",
                                                borderColor: "var(--deck-hero-input-border)",
                                                color: "var(--deck-hero-input-text)",
                                            }}
                                        >
                                            <option value="undergrad">Undergraduate</option>
                                            <option value="general">General</option>
                                            <option value="expert">Expert</option>
                                        </select>
                                    </div>
                                    <div>
                                        <label className="label" style={{ color: "var(--deck-hero-title)" }}>
                                            Tone
                                        </label>
                                        <select
                                            className="input"
                                            value={tone}
                                            onChange={(e) => setTone(e.target.value)}
                                            style={{
                                                background: "var(--deck-hero-input-bg)",
                                                borderColor: "var(--deck-hero-input-border)",
                                                color: "var(--deck-hero-input-text)",
                                            }}
                                        >
                                            <option value="academic_storytelling">Academic Storytelling</option>
                                            <option value="neutral">Neutral</option>
                                            <option value="concise">Concise</option>
                                        </select>
                                    </div>
                                </div>
                            </div>
                        )}

                        <button
                            className="btn btn-primary btn-lg"
                            disabled={topic.trim().length < 5}
                            onClick={handleSubmit}
                            style={{
                                width: "100%",
                                background: "var(--deck-hero-button-bg)",
                                color: "var(--deck-hero-button-text)",
                                fontWeight: 700,
                            }}
                        >
                            <FlaskConical size={16} />
                            Generate Deck Research
                        </button>
                    </div>
                </div>
            )}

            {/* ─── Running Stage ─── */}
            {stage === "running" && (
                <div
                    className="card"
                    style={{
                        width: "100%",
                        maxWidth: 920,
                        margin: "0 auto",
                        padding: 36,
                        textAlign: "center",
                        minHeight: 640,
                    }}
                >
                    <Loader2
                        size={40}
                        className="animate-spin"
                        style={{ color: "var(--accent)", margin: "0 auto 20px" }}
                    />
                    <h3
                        style={{
                            fontSize: 20,
                            fontWeight: 700,
                            marginBottom: 10,
                            lineHeight: 1.35,
                        }}
                    >
                        Researching: {topicPreview}
                    </h3>
                    <p
                        style={{
                            fontSize: 14,
                            color: "var(--text-secondary)",
                            marginBottom: 24,
                        }}
                    >
                        {progressMsg || "Gathering and synthesizing information..."}
                    </p>

                    <div className="progress-track" style={{ marginBottom: 12 }}>
                        <div className="progress-fill" style={{ width: `${progress}%` }} />
                    </div>

                    <div
                        style={{
                            display: "flex",
                            justifyContent: "space-between",
                            fontSize: 12,
                            color: "var(--text-muted)",
                            marginBottom: 14,
                        }}
                    >
                        <span>{Math.round(progress)}%</span>
                        <span>{formatTime(elapsed)}</span>
                    </div>

                    <div
                        style={{
                            textAlign: "left",
                            border: "1px solid var(--border)",
                            borderRadius: "var(--radius-md)",
                            background: "var(--bg-secondary)",
                            maxHeight: 360,
                            minHeight: 300,
                            overflowY: "auto",
                            padding: "12px 14px",
                        }}
                    >
                        {timeline.length === 0 ? (
                            <p style={{ fontSize: 12, color: "var(--text-muted)" }}>
                                Waiting for agent actions...
                            </p>
                        ) : (
                            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                                {timeline.slice().reverse().map((item) => (
                                    <div key={item.id} style={{ fontSize: 12 }}>
                                        <span
                                            className={`badge badge-${
                                                item.agent === "critic"
                                                    ? "warning"
                                                    : item.agent === "synthesizer"
                                                        ? "info"
                                                        : item.agent === "researcher"
                                                            ? "success"
                                                            : "neutral"
                                            }`}
                                            style={{ marginRight: 6 }}
                                        >
                                            {item.agent}
                                        </span>
                                        <span style={{ color: "var(--text-secondary)" }}>
                                            {item.message}
                                        </span>
                                        {typeof item.qualityScore === "number" && (
                                            <span style={{ marginLeft: 6, color: "var(--text-muted)" }}>
                                                score {item.qualityScore.toFixed(2)}
                                            </span>
                                        )}
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* ─── Done Stage ─── */}
            {stage === "done" && (
                <div className="card" style={{ maxWidth: 760, margin: "0 auto", padding: 34, textAlign: "center" }}>
                    <CheckCircle2
                        size={48}
                        style={{ color: "var(--success)", margin: "0 auto 16px" }}
                    />
                    <h3 style={{ fontSize: 18, fontWeight: 600, marginBottom: 8 }}>
                        Research Complete!
                    </h3>
                    <p style={{ fontSize: 14, color: "var(--text-secondary)", marginBottom: 24 }}>
                        Your research on <strong>&ldquo;{topic}&rdquo;</strong> is ready.
                        Continue to plan and generate your slide deck.
                    </p>

                    {runMeta.mode === "agentic" && runMeta.threshold_met === false && (
                        <div
                            className="card"
                            style={{
                                marginBottom: 18,
                                textAlign: "left",
                                background: "var(--warning-subtle)",
                                borderColor: "var(--warning-border)",
                                padding: 12,
                            }}
                        >
                            <p style={{ fontSize: 12, color: "var(--warning)", marginBottom: 4 }}>
                                Deep research finished at max iterations without reaching quality threshold.
                            </p>
                            <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                                The snapshot is still usable, but review citations/facts before presenting.
                            </p>
                        </div>
                    )}

                    {runMeta.mode === "agentic" && (
                        <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 16 }}>
                            Iterations: {runMeta.iterations_completed ?? "—"}
                            {typeof runMeta.quality_score === "number"
                                ? ` · Final score: ${runMeta.quality_score.toFixed(2)}`
                                : ""}
                        </p>
                    )}

                    <button
                        className="btn btn-primary btn-lg"
                        onClick={() => {
                            if (!runId) return;
                            router.push(
                                `/decks/new?snapshot=${runId}&theme=${encodeURIComponent(slideTheme)}`
                            );
                        }}
                        style={{ width: "100%" }}
                    >
                        Plan Slides
                        <ArrowRight size={16} />
                    </button>
                </div>
            )}

            {/* ─── Error Stage ─── */}
            {stage === "error" && (
                <div className="card" style={{ maxWidth: 760, margin: "0 auto", padding: 34, textAlign: "center" }}>
                    <AlertCircle
                        size={48}
                        style={{ color: "var(--error)", margin: "0 auto 16px" }}
                    />
                    <h3 style={{ fontSize: 18, fontWeight: 600, marginBottom: 8 }}>
                        Research Failed
                    </h3>
                    <p
                        style={{
                            fontSize: 13,
                            color: "var(--text-secondary)",
                            marginBottom: 8,
                            wordBreak: "break-word",
                        }}
                    >
                        {errorMsg}
                    </p>
                    <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 24 }}>
                        Check your API key in Settings, or try a different topic.
                    </p>
                    <button
                        className="btn btn-secondary"
                        onClick={() => {
                            setStage("form");
                            setProgress(0);
                            setRunId(null);
                            setErrorMsg("");
                            setTimeline([]);
                            setRunMeta({});
                            router.replace("/research");
                        }}
                    >
                        Try Again
                    </button>
                </div>
            )}
        </div>
    );
}
