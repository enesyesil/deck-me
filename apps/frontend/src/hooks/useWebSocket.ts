/** WebSocket hook for real-time progress updates. */

"use client";

import { useEffect, useRef, useCallback, useState } from "react";

export interface WsMessage {
    type: string;
    [key: string]: unknown;
}

export function useWebSocket(url: string = "ws://127.0.0.1:8000/ws/progress") {
    const wsRef = useRef<WebSocket | null>(null);
    const [connected, setConnected] = useState(false);
    const [lastMessage, setLastMessage] = useState<WsMessage | null>(null);
    const listenersRef = useRef<Map<string, Set<(msg: WsMessage) => void>>>(
        new Map()
    );
    const reconnectTimer = useRef<number | null>(null);
    const connectRef = useRef<() => void>(() => {});

    const scheduleReconnect = useCallback(() => {
        if (reconnectTimer.current) {
            clearTimeout(reconnectTimer.current);
        }
        reconnectTimer.current = window.setTimeout(() => {
            connectRef.current();
        }, 3000);
    }, []);

    const connect = useCallback(() => {
        if (wsRef.current?.readyState === WebSocket.OPEN) return;

        try {
            const ws = new WebSocket(url);

            ws.onopen = () => {
                setConnected(true);
                if (reconnectTimer.current) {
                    clearTimeout(reconnectTimer.current);
                    reconnectTimer.current = null;
                }
            };

            ws.onmessage = (event) => {
                try {
                    const msg: WsMessage = JSON.parse(event.data);
                    setLastMessage(msg);

                    // Dispatch to type-specific listeners
                    const typeListeners = listenersRef.current.get(msg.type);
                    if (typeListeners) {
                        typeListeners.forEach((cb) => cb(msg));
                    }

                    // Dispatch to wildcard listeners
                    const wildcardListeners = listenersRef.current.get("*");
                    if (wildcardListeners) {
                        wildcardListeners.forEach((cb) => cb(msg));
                    }
                } catch {
                    // Ignore non-JSON messages
                }
            };

            ws.onclose = () => {
                setConnected(false);
                // Reconnect after 3 seconds
                scheduleReconnect();
            };

            ws.onerror = () => {
                ws.close();
            };

            wsRef.current = ws;
        } catch {
            // Connection failed, retry
            scheduleReconnect();
        }
    }, [scheduleReconnect, url]);

    useEffect(() => {
        connectRef.current = connect;
    }, [connect]);

    useEffect(() => {
        connectRef.current();

        return () => {
            if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
            wsRef.current?.close();
        };
    }, []);

    /** Subscribe to messages of a specific type (or "*" for all). */
    const on = useCallback(
        (type: string, callback: (msg: WsMessage) => void) => {
            if (!listenersRef.current.has(type)) {
                listenersRef.current.set(type, new Set());
            }
            listenersRef.current.get(type)!.add(callback);

            // Return unsubscribe function
            return () => {
                listenersRef.current.get(type)?.delete(callback);
            };
        },
        []
    );

    return { connected, lastMessage, on };
}
