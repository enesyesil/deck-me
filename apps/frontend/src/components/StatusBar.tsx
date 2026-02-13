"use client";

import { useEffect, useState } from "react";
import { useAppStore } from "@/stores/appStore";
import { apiHelpers } from "@/lib/api";

export default function StatusBar() {
    const backendConnected = useAppStore((s) => s.backendConnected);
    const setBackendConnected = useAppStore((s) => s.setBackendConnected);
    const [version, setVersion] = useState<string>("");

    useEffect(() => {
        let mounted = true;

        const check = async () => {
            try {
                const health = await apiHelpers.health();
                if (mounted) {
                    setBackendConnected(true);
                    setVersion(health.version);
                }
            } catch {
                if (mounted) setBackendConnected(false);
            }
        };

        check();
        const interval = setInterval(check, 10_000);
        return () => {
            mounted = false;
            clearInterval(interval);
        };
    }, [setBackendConnected]);

    return (
        <div className="statusbar">
            {/* Connection indicator */}
            <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                {backendConnected ? (
                    <>
                        <div className="dot dot-green" />
                        <span>Connected</span>
                    </>
                ) : (
                    <>
                        <div className="dot dot-red" />
                        <span>Disconnected</span>
                    </>
                )}
            </div>

            {/* Version */}
            {version && <span>v{version}</span>}

            {/* Spacer */}
            <div style={{ flex: 1 }} />

            {/* Shortcuts hint */}
            <span>⌘N New Research · ⌘, Settings</span>
        </div>
    );
}
