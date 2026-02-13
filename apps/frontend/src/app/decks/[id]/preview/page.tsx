"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useState, useCallback } from "react";
import {
    ArrowLeft,
    Maximize,
    Download,
    Loader2,
} from "lucide-react";
import { apiHelpers } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";

export default function PreviewPage() {
    const params = useParams();
    const deckId = params.id as string;
    const sidebarCollapsed = useAppStore((s) => s.sidebarCollapsed);
    const [exporting, setExporting] = useState(false);
    const [exportError, setExportError] = useState("");

    const previewUrl = `http://127.0.0.1:8000/api/v1/decks/${deckId}/preview`;
    const sidebarWidth = sidebarCollapsed ? 60 : 220;

    const handleExport = useCallback(async () => {
        setExporting(true);
        setExportError("");
        try {
            await apiHelpers.exportDeck(deckId);
            // Download the exported PDF
            window.open(
                `http://127.0.0.1:8000/api/v1/export/decks/${deckId}/download`,
                "_blank"
            );
        } catch (err) {
            setExportError(
                err instanceof Error ? err.message : "Export failed"
            );
        } finally {
            setExporting(false);
        }
    }, [deckId]);

    return (
        <div
            style={{
                display: "flex",
                flexDirection: "column",
                height: "calc(100vh - var(--topbar-height) - var(--statusbar-height))",
                width: `calc(100vw - ${sidebarWidth}px)`,
                maxWidth: "none",
                position: "relative",
                left: "50%",
                transform: "translateX(-50%)",
                margin: "-24px 0",
            }}
        >
            {/* Toolbar */}
            <div
                style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "8px 16px",
                    borderBottom: "1px solid var(--border)",
                    background: "var(--bg-secondary)",
                }}
            >
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <Link href={`/decks/${deckId}`}>
                        <button className="btn btn-ghost btn-sm">
                            <ArrowLeft size={14} />
                            Back to Planner
                        </button>
                    </Link>
                </div>

                <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    {exportError && (
                        <span style={{ fontSize: 12, color: "var(--error)" }}>
                            {exportError}
                        </span>
                    )}
                    <button
                        className="btn btn-ghost btn-sm"
                        onClick={() => {
                            const iframe = document.querySelector("iframe");
                            iframe?.requestFullscreen();
                        }}
                    >
                        <Maximize size={14} />
                        Present
                    </button>
                    <button
                        className="btn btn-primary btn-sm"
                        onClick={handleExport}
                        disabled={exporting}
                    >
                        {exporting ? (
                            <>
                                <Loader2 size={14} className="animate-spin" />
                                Exporting…
                            </>
                        ) : (
                            <>
                                <Download size={14} />
                                Export PDF
                            </>
                        )}
                    </button>
                </div>
            </div>

            {/* Reveal.js iframe */}
            <div style={{ flex: 1, background: "var(--bg-tertiary)" }}>
                <iframe
                    src={previewUrl}
                    style={{
                        width: "100%",
                        height: "100%",
                        border: "none",
                    }}
                    title="Deck Preview"
                />
            </div>
        </div>
    );
}
