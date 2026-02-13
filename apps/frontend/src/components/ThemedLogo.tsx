"use client";

import Image from "next/image";
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { useSettingsStore } from "@/stores/settingsStore";

interface ThemedLogoProps {
    lightSrc: string;
    darkSrc: string;
    alt: string;
    width: number;
    height: number;
    style?: CSSProperties;
    className?: string;
    priority?: boolean;
}

export default function ThemedLogo({
    lightSrc,
    darkSrc,
    alt,
    width,
    height,
    style,
    className,
    priority = false,
}: ThemedLogoProps) {
    const colorMode = useSettingsStore((s) => s.colorMode);
    const [systemDark, setSystemDark] = useState(false);

    useEffect(() => {
        if (typeof window === "undefined") return;
        const media = window.matchMedia("(prefers-color-scheme: dark)");
        const update = () => setSystemDark(media.matches);
        update();
        media.addEventListener("change", update);
        return () => media.removeEventListener("change", update);
    }, []);

    const resolvedSrc = useMemo(() => {
        const dark = colorMode === "dark" || (colorMode === "system" && systemDark);
        return dark ? darkSrc : lightSrc;
    }, [colorMode, systemDark, darkSrc, lightSrc]);

    return (
        <Image
            src={resolvedSrc}
            alt={alt}
            width={width}
            height={height}
            style={style}
            className={className}
            priority={priority}
        />
    );
}
