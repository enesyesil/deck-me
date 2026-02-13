"use client";

import { usePathname } from "next/navigation";
import { ChevronRight, Command } from "lucide-react";

const PATH_LABELS: Record<string, string> = {
    "/": "Home",
    "/research": "Research",
    "/decks": "Decks",
    "/settings": "Settings",
};

export default function TopBar() {
    const pathname = usePathname();

    const segments = pathname.split("/").filter(Boolean);
    const crumbs = segments.length === 0
        ? ["Home"]
        : segments.map((s, i) => {
            const path = "/" + segments.slice(0, i + 1).join("/");
            const raw = PATH_LABELS[path] ?? s.replaceAll("-", " ");
            return raw.length > 24 ? `${raw.slice(0, 32)}…` : raw;
        });

    return (
        <div className="topbar">
            <div className="topbar-path">
                <span className="topbar-path-dot" />
                {crumbs.map((crumb, i) => (
                    <span key={i} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                        {i > 0 && <ChevronRight size={12} style={{ color: "var(--text-muted)" }} />}
                        <span className={`topbar-crumb ${i === crumbs.length - 1 ? "current" : ""}`}>
                            {crumb}
                        </span>
                    </span>
                ))}
            </div>

            <div className="topbar-actions">
                <span className="topbar-chip">
                    Deck-Me Workspace
                </span>
                <button className="topbar-shortcut" type="button" aria-label="Keyboard shortcut hint">
                    <Command size={12} />
                    <span>K</span>
                </button>
            </div>
        </div>
    );
}
