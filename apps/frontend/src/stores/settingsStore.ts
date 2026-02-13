/** Persisted user settings. */

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface SettingsState {
    colorMode: "system" | "light" | "dark";
    setColorMode: (mode: "system" | "light" | "dark") => void;

    defaultProvider: string;
    setDefaultProvider: (provider: string) => void;

    defaultTheme: string;
    setDefaultTheme: (theme: string) => void;

    defaultDepth: string;
    setDefaultDepth: (depth: string) => void;
}

export const useSettingsStore = create<SettingsState>()(
    persist(
        (set) => ({
            colorMode: "system",
            setColorMode: (mode) => set({ colorMode: mode }),

            defaultProvider: "openai",
            setDefaultProvider: (provider) => set({ defaultProvider: provider }),

            defaultTheme: "minimal-classic",
            setDefaultTheme: (theme) => set({ defaultTheme: theme }),

            defaultDepth: "standard",
            setDefaultDepth: (depth) => set({ defaultDepth: depth }),
        }),
        { name: "deck-me-settings" }
    )
);
