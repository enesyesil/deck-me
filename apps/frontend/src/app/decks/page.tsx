"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { LayoutDashboard, Loader2, Calendar } from "lucide-react";
import { apiHelpers, type DeckInfo } from "@/lib/api";

export default function DecksPage() {
    const [decks, setDecks] = useState<DeckInfo[]>([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        async function load() {
            try {
                const data = await apiHelpers.listDecks();
                setDecks(data);
            } catch {
                // Backend may not be running
            } finally {
                setLoading(false);
            }
        }
        load();
    }, []);

    return (
        <div style={{ paddingTop: 24 }}>
            <div style={{ marginBottom: 32 }}>
                <h1
                    style={{
                        fontSize: 24,
                        fontWeight: 700,
                        letterSpacing: "-0.03em",
                        marginBottom: 4,
                    }}
                >
                    Decks
                </h1>
                <p style={{ fontSize: 14, color: "var(--text-secondary)" }}>
                    Your generated presentations and slide decks.
                </p>
            </div>

            {loading ? (
                <div style={{ paddingTop: 60, textAlign: "center" }}>
                    <Loader2
                        size={32}
                        className="animate-spin"
                        style={{ color: "var(--accent)", margin: "0 auto 12px" }}
                    />
                    <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                        Loading decks…
                    </p>
                </div>
            ) : decks.length === 0 ? (
                <div className="empty-state" style={{ paddingTop: 60 }}>
                    <LayoutDashboard size={48} />
                    <h3>No decks created yet</h3>
                    <p>
                        Research a topic first, then generate a presentation from the
                        results.
                    </p>
                    <Link href="/research">
                        <button className="btn btn-primary" style={{ marginTop: 8 }}>
                            Start Research
                        </button>
                    </Link>
                </div>
            ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {decks.map((deck) => (
                        <Link
                            key={deck.id}
                            href={`/decks/${deck.id}/preview`}
                            style={{ textDecoration: "none" }}
                        >
                            <div
                                className="card card-clickable"
                                style={{
                                    padding: 16,
                                    display: "flex",
                                    alignItems: "center",
                                    justifyContent: "space-between",
                                }}
                            >
                                <div
                                    style={{
                                        display: "flex",
                                        alignItems: "center",
                                        gap: 12,
                                    }}
                                >
                                    <div
                                        style={{
                                            width: 40,
                                            height: 40,
                                            borderRadius: "var(--radius-md)",
                                            background: "var(--accent-subtle)",
                                            display: "flex",
                                            alignItems: "center",
                                            justifyContent: "center",
                                        }}
                                    >
                                        <LayoutDashboard
                                            size={20}
                                            style={{ color: "var(--accent)" }}
                                        />
                                    </div>
                                    <div>
                                        <div
                                            style={{
                                                fontSize: 14,
                                                fontWeight: 600,
                                                color: "var(--text-primary)",
                                            }}
                                        >
                                            Deck {deck.id.slice(0, 12)}…
                                        </div>
                                        <div
                                            style={{
                                                fontSize: 12,
                                                color: "var(--text-muted)",
                                                display: "flex",
                                                alignItems: "center",
                                                gap: 4,
                                            }}
                                        >
                                            <Calendar size={10} />
                                            {new Date(deck.created_at).toLocaleDateString()}
                                        </div>
                                    </div>
                                </div>
                                <span
                                    className={`badge badge-${deck.status === "ready" ? "success" : "neutral"}`}
                                >
                                    {deck.status}
                                </span>
                            </div>
                        </Link>
                    ))}
                </div>
            )}
        </div>
    );
}
