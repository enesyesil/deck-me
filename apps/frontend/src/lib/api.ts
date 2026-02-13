/** Typed API client for the Deck-Me backend. */

const API_BASE = "http://127.0.0.1:8000/api/v1";

export interface ApiResponse<T> {
    ok: boolean;
    data?: T;
    error?: { code: string; message: string };
}

export class ApiError extends Error {
    code: string;
    constructor(err: { code: string; message: string }) {
        super(err.message);
        this.code = err.code;
        this.name = "ApiError";
    }
}

async function request<T>(
    path: string,
    options: RequestInit = {}
): Promise<T> {
    const res = await fetch(`${API_BASE}${path}`, {
        headers: { "Content-Type": "application/json", ...options.headers },
        ...options,
    });

    const json: ApiResponse<T> = await res.json();

    if (!json.ok || json.error) {
        throw new ApiError(
            json.error ?? { code: "UNKNOWN", message: "Request failed" }
        );
    }

    return json.data as T;
}

export const api = {
    get: <T>(path: string) => request<T>(path),

    post: <T>(path: string, body: unknown) =>
        request<T>(path, {
            method: "POST",
            body: JSON.stringify(body),
        }),

    delete: <T>(path: string) =>
        request<T>(path, { method: "DELETE" }),
};

// ─── Typed helpers ──────────────────────────────────────

export interface HealthResponse {
    status: string;
    version: string;
}

export interface ProviderInfo {
    id: string;
    configured: boolean;
}

export interface ThemeInfo {
    id: string;
    name: string;
}

export interface ResearchRun {
    id: string;
    status: string;
    snapshot_id?: string;
    provider_id?: string;
    model?: string;
    duration_ms?: number;
    error?: unknown;
    mode?: "single_pass" | "agentic";
    iterations_completed?: number | null;
    quality_score?: number | null;
    threshold_met?: boolean | null;
    created_at: string;
    topic?: string;
}

export interface ResearchIterationEvent {
    id: string;
    step_number: number;
    agent: string;
    content: unknown;
    created_at: string;
}

export interface DeckInfo {
    id: string;
    status: string;
    plan_id: string;
    snapshot_id: string;
    preview_html_path?: string;
    exported_pdf_path?: string;
    created_at: string;
}

export const apiHelpers = {
    health: () => api.get<HealthResponse>("/health"),
    themes: () => api.get<ThemeInfo[]>("/settings/themes"),
    providers: () =>
        api.get<{ available: string[]; all: ProviderInfo[] }>("/settings/providers"),
    keyStatus: (provider: string) =>
        api.get<{ provider: string; configured: boolean }>(
            `/settings/api-keys/${provider}/status`
        ),
    saveKey: (provider: string, key: string) =>
        api.post("/settings/api-keys", { provider, key }),
    deleteKey: (provider: string) =>
        api.delete(`/settings/api-keys/${provider}`),

    createResearch: (body: {
        topic: string;
        audience?: string;
        tone?: string;
        depth?: string;
    }) => api.post<{ id: string; status: string }>("/research", body),

    listResearch: () => api.get<ResearchRun[]>("/research"),
    getResearch: (id: string) => api.get<ResearchRun>(`/research/${id}`),
    getSnapshot: (runId: string) => api.get<unknown>(`/research/${runId}/snapshot`),
    getResearchIterations: (runId: string) =>
        api.get<ResearchIterationEvent[]>(`/research/${runId}/iterations`),

    createDeck: (body: {
        snapshot_id: string;
        theme_id?: string;
        max_slides?: number;
    }) => api.post<DeckInfo>("/decks", body),

    listDecks: () => api.get<DeckInfo[]>("/decks"),
    getDeck: (id: string) => api.get<DeckInfo>(`/decks/${id}`),
    exportDeck: (id: string) =>
        api.post<{ deck_id: string; format: string; path: string }>(
            `/export/decks/${id}`,
            {}
        ),

    searchMedia: (q: string, limit = 5) =>
        api.get<unknown[]>(`/media/search?q=${encodeURIComponent(q)}&limit=${limit}`),
};
