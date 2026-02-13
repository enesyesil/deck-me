"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
    Home,
    FlaskConical,
    LayoutDashboard,
    Settings,
    PanelLeftClose,
    PanelLeft,
} from "lucide-react";
import { useAppStore } from "@/stores/appStore";
import ThemedLogo from "@/components/ThemedLogo";

const NAV_ITEMS = [
    { href: "/", label: "Home", icon: Home },
    { href: "/research", label: "Research", icon: FlaskConical },
    { href: "/decks", label: "Decks", icon: LayoutDashboard },
    { href: "/settings", label: "Settings", icon: Settings },
];

export default function Sidebar() {
    const pathname = usePathname();
    const collapsed = useAppStore((s) => s.sidebarCollapsed);
    const toggle = useAppStore((s) => s.toggleSidebar);
    const backendConnected = useAppStore((s) => s.backendConnected);

    return (
        <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
            {/* Logo / Brand */}
            <div
                style={{
                    padding: "12px 12px 10px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: collapsed ? "center" : "space-between",
                    borderBottom: "1px solid var(--shell-sidebar-border)",
                }}
            >
                <div
                    style={{
                        padding: "6px 8px",
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        minWidth: 0,
                    }}
                >
                    <ThemedLogo
                        lightSrc="/logo.png"
                        darkSrc="/logo.png"
                        alt="Deck-Me"
                        width={608}
                        height={200}
                        style={{
                            height: collapsed ? 24 : 32,
                            width: "auto",
                            objectFit: "contain",
                            filter: "var(--shell-logo-shadow)",
                        }}
                    />
                    {!collapsed && (
                        <span
                            style={{
                                fontSize: 16,
                                fontWeight: 800,
                                letterSpacing: "-0.02em",
                                color: "var(--text-primary)",
                                lineHeight: 1,
                                whiteSpace: "nowrap",
                            }}
                        >
                            Deck Me!
                        </span>
                    )}
                </div>

                {!collapsed && (
                    <button
                        className="btn btn-ghost btn-icon"
                        onClick={toggle}
                        title="Collapse sidebar"
                    >
                        <PanelLeftClose size={24} />
                    </button>
                )}
            </div>
            {collapsed && (
                <div style={{ display: "flex", justifyContent: "center", padding: "0 0 4px" }}>
                    <button
                        className="btn btn-ghost btn-icon"
                        onClick={toggle}
                        title="Expand sidebar"
                    >
                        <PanelLeft size={16} />
                    </button>
                </div>
            )}

            {/* Navigation */}
            <nav className="nav-section" style={{ flex: 1 }}>
                {!collapsed && (
                    <div className="sidebar-caption">Workspace</div>
                )}
                {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
                    const isActive =
                        href === "/"
                            ? pathname === "/"
                            : pathname.startsWith(href);

                    return (
                        <Link key={href} href={href} className={`nav-item ${isActive ? "active" : ""}`}>
                            <Icon size={18} className="icon" />
                            {!collapsed && <span>{label}</span>}
                        </Link>
                    );
                })}
            </nav>

            {/* Footer */}
            {!collapsed && (
                <div className="sidebar-footer">
                    <div className="sidebar-health">
                        <div className={`dot ${backendConnected ? "dot-green" : "dot-yellow"}`} />
                        <span>{backendConnected ? "Backend connected" : "Backend reconnecting"}</span>
                    </div>
                    <div className="sidebar-version-row">
                        <span>Deck-Me</span>
                        <span>v0.1.0</span>
                    </div>
                </div>
            )}
        </aside>
    );
}
