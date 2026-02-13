/** React Query + Theme provider wrapper. */

"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import { useSettingsStore } from "@/stores/settingsStore";

const queryClient = new QueryClient({
    defaultOptions: {
        queries: {
            staleTime: 30_000,
            retry: 1,
            refetchOnWindowFocus: false,
        },
    },
});

function ThemeApplier() {
    const colorMode = useSettingsStore((s) => s.colorMode);

    useEffect(() => {
        const root = document.documentElement;
        if (colorMode === "system") {
            root.removeAttribute("data-theme");
        } else {
            root.setAttribute("data-theme", colorMode);
        }
    }, [colorMode]);

    return null;
}

export default function Providers({ children }: { children: ReactNode }) {
    return (
        <QueryClientProvider client={queryClient}>
            <ThemeApplier />
            {children}
        </QueryClientProvider>
    );
}
