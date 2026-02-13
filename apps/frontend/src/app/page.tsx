"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import {
  FlaskConical,
  LayoutDashboard,
  Settings,
  Sparkles,
  FolderOpen,
  Clock,
  Calendar,
} from "lucide-react";
import { apiHelpers, type DeckInfo } from "@/lib/api";
import ThemedLogo from "@/components/ThemedLogo";

export default function HomePage() {
  const [recentDecks, setRecentDecks] = useState<DeckInfo[]>([]);

  useEffect(() => {
    async function load() {
      try {
        const decks = await apiHelpers.listDecks();
        setRecentDecks(decks.slice(0, 5));
      } catch {
        // Backend may not be running
      }
    }
    load();
  }, []);

  return (
    <div style={{ paddingTop: 24 }}>
      {/* Hero */}
      <div
        style={{
          marginBottom: 40,
          border: "1px solid var(--deck-hero-border)",
          padding: "30px 28px",
          background: "var(--deck-hero-bg)",
          boxShadow: "var(--deck-hero-shadow)",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 24,
            flexWrap: "wrap",
            marginBottom: 16,
          }}
        >
          <ThemedLogo
            lightSrc="/logo.png"
            darkSrc="/logo.png"
            alt="Deck-Me Logo"
            width={744}
            height={549}
            style={{
              height: 220,
              width: "auto",
              filter: "var(--deck-hero-logo-shadow)",
            }}
            priority
          />
          <div
            style={{
              fontSize: "clamp(30px, 7vw, 56px)",
              fontWeight: 500,
              lineHeight: 1,
              letterSpacing: "-0.03em",
              color: "var(--deck-hero-title)",
            }}
          >
            Deck Me!
          </div>
        </div>
        <h1
          style={{
            fontSize: 24,
            fontWeight: 500,
            letterSpacing: "-0.03em",
            marginBottom: 8,
            color: "var(--deck-hero-title)",
          }}
        >
          AI-Powered Decks, Faster
        </h1>
        <p
          style={{
            fontSize: 15,
            color: "var(--deck-hero-text)",
            maxWidth: 560,
            lineHeight: 1.6,
          }}
        >
          Start with a topic, run deep research loops, and turn verified facts
          into polished slides with export-ready layouts.
        </p>
      </div>

      {/* Quick Actions */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(3, 1fr)",
          gap: 16,
          marginBottom: 40,
        }}
      >
        <Link href="/research" style={{ textDecoration: "none" }}>
          <div className="card card-clickable" style={{ textAlign: "center", padding: 28 }}>
            <div
              className="flex-center"
              style={{
                width: 52,
                height: 52,
                borderRadius: "var(--radius-lg)",
                background: "var(--accent-subtle)",
                margin: "0 auto 14px",
              }}
            >
              <Sparkles size={24} style={{ color: "var(--accent)" }} />
            </div>
            <div
              style={{
                fontSize: 14,
                fontWeight: 600,
                color: "var(--text-primary)",
                marginBottom: 4,
              }}
            >
              New Research
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              Start from any topic
            </div>
          </div>
        </Link>

        <Link href="/decks" style={{ textDecoration: "none" }}>
          <div className="card card-clickable" style={{ textAlign: "center", padding: 28 }}>
            <div
              className="flex-center"
              style={{
                width: 52,
                height: 52,
                borderRadius: "var(--radius-lg)",
                background: "var(--success-subtle)",
                margin: "0 auto 14px",
              }}
            >
              <FolderOpen size={24} style={{ color: "var(--success)" }} />
            </div>
            <div
              style={{
                fontSize: 14,
                fontWeight: 600,
                color: "var(--text-primary)",
                marginBottom: 4,
              }}
            >
              Open Recent
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              View your slide decks
            </div>
          </div>
        </Link>

        <Link href="/settings" style={{ textDecoration: "none" }}>
          <div className="card card-clickable" style={{ textAlign: "center", padding: 28 }}>
            <div
              className="flex-center"
              style={{
                width: 52,
                height: 52,
                borderRadius: "var(--radius-lg)",
                background: "var(--warning-subtle)",
                margin: "0 auto 14px",
              }}
            >
              <Settings size={24} style={{ color: "var(--warning)" }} />
            </div>
            <div
              style={{
                fontSize: 14,
                fontWeight: 600,
                color: "var(--text-primary)",
                marginBottom: 4,
              }}
            >
              Settings
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              API keys & preferences
            </div>
          </div>
        </Link>
      </div>

      {/* Recent Decks */}
      <div>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 16,
          }}
        >
          <Clock size={16} style={{ color: "var(--text-muted)" }} />
          <span
            style={{
              fontSize: 13,
              fontWeight: 600,
              textTransform: "uppercase",
              letterSpacing: "0.05em",
              color: "var(--text-muted)",
            }}
          >
            Recent Decks
          </span>
        </div>

        {recentDecks.length === 0 ? (
          <div className="empty-state">
            <LayoutDashboard size={40} />
            <h3>No decks yet</h3>
            <p>
              Start by researching a topic. Your generated presentations
              will appear here.
            </p>
            <Link href="/research">
              <button className="btn btn-primary" style={{ marginTop: 8 }}>
                <FlaskConical size={14} />
                Start Research
              </button>
            </Link>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {recentDecks.map((deck) => (
              <Link
                key={deck.id}
                href={`/decks/${deck.id}/preview`}
                style={{ textDecoration: "none" }}
              >
                <div
                  className="card card-clickable"
                  style={{
                    padding: 14,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <LayoutDashboard size={16} style={{ color: "var(--accent)" }} />
                    <span style={{ fontSize: 13, fontWeight: 600 }}>
                      Deck {deck.id.slice(0, 12)}…
                    </span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span
                      className={`badge badge-${deck.status === "ready" ? "success" : "neutral"}`}
                    >
                      {deck.status}
                    </span>
                    <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      <Calendar size={10} style={{ marginRight: 3 }} />
                      {new Date(deck.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
