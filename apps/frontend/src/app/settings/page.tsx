"use client";

import { useState, useEffect, useCallback } from "react";
import {
    Key,
    CheckCircle2,
    XCircle,
    Eye,
    EyeOff,
    Palette,
    Monitor,
    Sun,
    Moon,
    Info,
    Loader2,
} from "lucide-react";
import { apiHelpers, type ThemeInfo } from "@/lib/api";
import { useSettingsStore } from "@/stores/settingsStore";

const PROVIDERS = [
    { id: "openai", label: "OpenAI", hint: "GPT-4o, GPT-4o mini" },
    { id: "anthropic", label: "Anthropic", hint: "Coming soon", disabled: true },
    { id: "google", label: "Google Gemini", hint: "Coming soon", disabled: true },
];

export default function SettingsPage() {
    const colorMode = useSettingsStore((s) => s.colorMode);
    const setColorMode = useSettingsStore((s) => s.setColorMode);
    const defaultTheme = useSettingsStore((s) => s.defaultTheme);
    const setDefaultTheme = useSettingsStore((s) => s.setDefaultTheme);

    const [themes, setThemes] = useState<ThemeInfo[]>([]);
    const [providerStatus, setProviderStatus] = useState<Record<string, boolean>>({});
    const [keyInputs, setKeyInputs] = useState<Record<string, string>>({});
    const [showKeys, setShowKeys] = useState<Record<string, boolean>>({});
    const [saving, setSaving] = useState<Record<string, boolean>>({});
    const [version, setVersion] = useState("");

    // Load initial data
    useEffect(() => {
        const load = async () => {
            try {
                const [themeData, healthData] = await Promise.all([
                    apiHelpers.themes(),
                    apiHelpers.health(),
                ]);
                setThemes(themeData);
                setVersion(healthData.version);

                // Check each provider
                for (const p of PROVIDERS) {
                    try {
                        const status = await apiHelpers.keyStatus(p.id);
                        setProviderStatus((prev) => ({ ...prev, [p.id]: status.configured }));
                    } catch {
                        setProviderStatus((prev) => ({ ...prev, [p.id]: false }));
                    }
                }
            } catch {
                // Backend may not be running
            }
        };
        load();
    }, []);

    const handleSaveKey = useCallback(async (provider: string) => {
        const key = keyInputs[provider];
        if (!key || key.length < 10) return;

        setSaving((prev) => ({ ...prev, [provider]: true }));
        try {
            await apiHelpers.saveKey(provider, key);
            setProviderStatus((prev) => ({ ...prev, [provider]: true }));
            setKeyInputs((prev) => ({ ...prev, [provider]: "" }));
        } catch {
            // Show error
        } finally {
            setSaving((prev) => ({ ...prev, [provider]: false }));
        }
    }, [keyInputs]);

    return (
        <div style={{ paddingTop: 24 }}>
            <h1
                style={{
                    fontSize: 24,
                    fontWeight: 700,
                    letterSpacing: "-0.03em",
                    marginBottom: 32,
                }}
            >
                Settings
            </h1>

            {/* ─── API Keys ─── */}
            <section style={{ marginBottom: 40 }}>
                <div
                    style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        marginBottom: 16,
                    }}
                >
                    <Key size={16} style={{ color: "var(--text-muted)" }} />
                    <h2 style={{ fontSize: 15, fontWeight: 600 }}>API Keys</h2>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    {PROVIDERS.map((provider) => (
                        <div
                            key={provider.id}
                            className="card"
                            style={{
                                padding: 16,
                                opacity: provider.disabled ? 0.5 : 1,
                            }}
                        >
                            <div
                                style={{
                                    display: "flex",
                                    alignItems: "center",
                                    justifyContent: "space-between",
                                    marginBottom: providerStatus[provider.id] ? 0 : 12,
                                }}
                            >
                                <div>
                                    <div style={{ fontSize: 14, fontWeight: 600 }}>
                                        {provider.label}
                                    </div>
                                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                                        {provider.hint}
                                    </div>
                                </div>
                                <div>
                                    {providerStatus[provider.id] ? (
                                        <span className="badge badge-success">
                                            <CheckCircle2 size={12} style={{ marginRight: 4 }} />
                                            Configured
                                        </span>
                                    ) : (
                                        <span className="badge badge-neutral">
                                            <XCircle size={12} style={{ marginRight: 4 }} />
                                            Not set
                                        </span>
                                    )}
                                </div>
                            </div>

                            {!provider.disabled && !providerStatus[provider.id] && (
                                <div style={{ display: "flex", gap: 8 }}>
                                    <div style={{ position: "relative", flex: 1 }}>
                                        <input
                                            className="input"
                                            type={showKeys[provider.id] ? "text" : "password"}
                                            placeholder={`Enter ${provider.label} API key`}
                                            value={keyInputs[provider.id] ?? ""}
                                            onChange={(e) =>
                                                setKeyInputs((prev) => ({
                                                    ...prev,
                                                    [provider.id]: e.target.value,
                                                }))
                                            }
                                            style={{ paddingRight: 36 }}
                                        />
                                        <button
                                            className="btn btn-ghost btn-icon"
                                            style={{
                                                position: "absolute",
                                                right: 4,
                                                top: "50%",
                                                transform: "translateY(-50%)",
                                            }}
                                            onClick={() =>
                                                setShowKeys((prev) => ({
                                                    ...prev,
                                                    [provider.id]: !prev[provider.id],
                                                }))
                                            }
                                        >
                                            {showKeys[provider.id] ? (
                                                <EyeOff size={14} />
                                            ) : (
                                                <Eye size={14} />
                                            )}
                                        </button>
                                    </div>
                                    <button
                                        className="btn btn-primary"
                                        disabled={
                                            !keyInputs[provider.id] ||
                                            keyInputs[provider.id].length < 10 ||
                                            saving[provider.id]
                                        }
                                        onClick={() => handleSaveKey(provider.id)}
                                    >
                                        {saving[provider.id] ? (
                                            <Loader2 size={14} className="animate-spin" />
                                        ) : (
                                            "Save"
                                        )}
                                    </button>
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            </section>

            {/* ─── Appearance ─── */}
            <section style={{ marginBottom: 40 }}>
                <div
                    style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        marginBottom: 16,
                    }}
                >
                    <Palette size={16} style={{ color: "var(--text-muted)" }} />
                    <h2 style={{ fontSize: 15, fontWeight: 600 }}>Appearance</h2>
                </div>

                <div className="card" style={{ padding: 16 }}>
                    <label className="label" style={{ marginBottom: 10 }}>
                        Color Mode
                    </label>
                    <div style={{ display: "flex", gap: 8 }}>
                        {(
                            [
                                { value: "system", icon: Monitor, label: "System" },
                                { value: "light", icon: Sun, label: "Light" },
                                { value: "dark", icon: Moon, label: "Dark" },
                            ] as const
                        ).map(({ value, icon: Icon, label }) => (
                            <button
                                key={value}
                                className={`btn ${colorMode === value ? "btn-primary" : "btn-secondary"}`}
                                onClick={() => setColorMode(value)}
                                style={{ flex: 1 }}
                            >
                                <Icon size={14} />
                                {label}
                            </button>
                        ))}
                    </div>
                </div>
            </section>

            {/* ─── Default Theme ─── */}
            <section style={{ marginBottom: 40 }}>
                <div
                    style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        marginBottom: 16,
                    }}
                >
                    <Palette size={16} style={{ color: "var(--text-muted)" }} />
                    <h2 style={{ fontSize: 15, fontWeight: 600 }}>Default Presentation Theme</h2>
                </div>

                <div className="card" style={{ padding: 16 }}>
                    <select
                        className="input"
                        value={defaultTheme}
                        onChange={(e) => setDefaultTheme(e.target.value)}
                    >
                        {themes.map((t) => (
                            <option key={t.id} value={t.id}>
                                {t.name}
                            </option>
                        ))}
                        {themes.length === 0 && (
                            <option value="minimal-classic">Minimal Classic</option>
                        )}
                    </select>
                </div>
            </section>

            {/* ─── About ─── */}
            <section>
                <div
                    style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        marginBottom: 16,
                    }}
                >
                    <Info size={16} style={{ color: "var(--text-muted)" }} />
                    <h2 style={{ fontSize: 15, fontWeight: 600 }}>About</h2>
                </div>

                <div className="card" style={{ padding: 16 }}>
                    <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: 13 }}>
                        <div>
                            <span style={{ color: "var(--text-muted)" }}>Version: </span>
                            <span>{version || "—"}</span>
                        </div>
                        <div>
                            <span style={{ color: "var(--text-muted)" }}>License: </span>
                            <span>MIT</span>
                        </div>
                        <div style={{ color: "var(--text-muted)", fontSize: 12, marginTop: 4 }}>
                            All data stays on your Mac. No telemetry, no cloud.
                        </div>
                    </div>
                </div>
            </section>
        </div>
    );
}
