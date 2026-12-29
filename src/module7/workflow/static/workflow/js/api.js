const API_BASE = "/api/v1";

export class ApiError extends Error {
    constructor(status, problem = null, fallbackMessage = "") {
        const detail =
            (problem && typeof problem === "object" && (problem.detail || problem.title)) ||
            fallbackMessage ||
            `Запрос завершился с ошибкой (HTTP ${status || "сеть"}).`;
        super(detail);
        this.name = "ApiError";
        this.status = status;
        this.problem = problem;
    }

    get detail() {
        return this.problem?.detail || this.message;
    }

    get title() {
        return this.problem?.title || (this.status ? `HTTP ${this.status}` : "Ошибка сети");
    }

    fieldErrors() {
        const errors = this.problem?.errors;
        if (!errors || typeof errors !== "object") return [];
        const result = [];
        for (const [field, value] of Object.entries(errors)) {
            if (Array.isArray(value)) {
                for (const item of value) {
                    result.push({ field, message: stringifyErrorValue(item) });
                }
            } else {
                result.push({ field, message: stringifyErrorValue(value) });
            }
        }
        return result;
    }

    fieldMessage(field) {
        const entries = this.fieldErrors().filter((item) => item.field === field);
        return entries.map((item) => item.message).join(" ");
    }
}

function stringifyErrorValue(value) {
    if (value === null || value === undefined) return "";
    if (typeof value === "string") return value;
    if (Array.isArray(value)) return value.map(stringifyErrorValue).join(" ");
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
}

function readCookie(name) {
    const target = `${name}=`;
    for (const chunk of document.cookie ? document.cookie.split(";") : []) {
        const trimmed = chunk.trim();
        if (trimmed.startsWith(target)) {
            return decodeURIComponent(trimmed.slice(target.length));
        }
    }
    return "";
}

function csrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta?.getAttribute("content") || readCookie("csrftoken");
}

function buildHeaders(method, body, extraHeaders = {}) {
    const headers = {
        Accept: "application/json, application/problem+json",
        ...extraHeaders,
    };
    const upper = method.toUpperCase();
    if (!["GET", "HEAD", "OPTIONS"].includes(upper)) {
        const token = csrfToken();
        if (token) headers["X-CSRFToken"] = token;
    }
    if (body !== undefined && body !== null && !(body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }
    return headers;
}

async function parseErrorResponse(response) {
    const contentType = response.headers.get("content-type") || "";
    let problem = null;
    if (contentType.includes("json")) {
        try {
            problem = await response.json();
        } catch {
            problem = null;
        }
    }
    return new ApiError(response.status, problem);
}

export async function apiRequest(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const init = {
        method,
        credentials: "same-origin",
        headers: buildHeaders(method, options.body, options.headers),
        signal: options.signal,
    };
    if (options.body !== undefined && options.body !== null) {
        init.body =
            options.body instanceof FormData ? options.body : JSON.stringify(options.body);
    }

    let response;
    try {
        response = await fetch(`${API_BASE}${path}`, init);
    } catch (error) {
        if (error?.name === "AbortError") throw error;
        throw new ApiError(
            0,
            null,
            "Не удалось подключиться к серверу. Проверьте соединение и повторите попытку."
        );
    }

    if (response.status === 401) {
        window.dispatchEvent(new CustomEvent("workflow:unauthorized"));
    }
    if (response.status === 204) return null;
    if (!response.ok) throw await parseErrorResponse(response);

    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("json")) {
        return response.json();
    }
    return response.text();
}

export async function apiDownload(path, options = {}) {
    let response;
    try {
        response = await fetch(`${API_BASE}${path}`, {
            method: "GET",
            credentials: "same-origin",
            headers: { Accept: "text/csv, application/problem+json" },
            signal: options.signal,
        });
    } catch (error) {
        if (error?.name === "AbortError") throw error;
        throw new ApiError(
            0,
            null,
            "Не удалось подключиться к серверу. Проверьте соединение и повторите попытку."
        );
    }
    if (response.status === 401) {
        window.dispatchEvent(new CustomEvent("workflow:unauthorized"));
    }
    if (!response.ok) throw await parseErrorResponse(response);

    const blob = await response.blob();
    const disposition = response.headers.get("content-disposition") || "";
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    return {
        blob,
        filename: match ? match[1] : "applications_report.csv",
    };
}

export function queryString(params) {
    const search = new URLSearchParams();
    for (const [key, value] of Object.entries(params || {})) {
        if (value === undefined || value === null || value === "") continue;
        search.set(key, String(value));
    }
    const text = search.toString();
    return text ? `?${text}` : "";
}

export const api = {
    get: (path, options = {}) => apiRequest(path, { ...options, method: "GET" }),
    post: (path, body, options = {}) =>
        apiRequest(path, { ...options, method: "POST", body }),
    patch: (path, body, options = {}) =>
        apiRequest(path, { ...options, method: "PATCH", body }),
    delete: (path, options = {}) => apiRequest(path, { ...options, method: "DELETE" }),
    download: apiDownload,
};
