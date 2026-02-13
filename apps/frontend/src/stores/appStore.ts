/** Global application state. */

import { create } from "zustand";

interface AppState {
    // Sidebar
    sidebarCollapsed: boolean;
    toggleSidebar: () => void;

    // Active entities
    activeResearchId: string | null;
    setActiveResearch: (id: string | null) => void;

    activeDeckId: string | null;
    setActiveDeck: (id: string | null) => void;

    // Connection
    backendConnected: boolean;
    setBackendConnected: (connected: boolean) => void;
}

export const useAppStore = create<AppState>((set) => ({
    sidebarCollapsed: false,
    toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),

    activeResearchId: null,
    setActiveResearch: (id) => set({ activeResearchId: id }),

    activeDeckId: null,
    setActiveDeck: (id) => set({ activeDeckId: id }),

    backendConnected: false,
    setBackendConnected: (connected) => set({ backendConnected: connected }),
}));
