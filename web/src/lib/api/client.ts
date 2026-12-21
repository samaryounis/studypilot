// The only place in the web app that calls fetch.

import { useUiStore } from "@/stores/uiStore";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
// The free API host sleeps when idle; waking takes up to a minute. After this
// long without an answer we tell the student instead of looking broken.
const WAKING_AFTER_MS = 5000;
let pending = 0;

export class ApiError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type AuthHooks = {
  /** The signed-in user's access token, or null in dev mode / signed out. */
  getToken: () => Promise<string | null>;
  /** Called on 401: the session is gone or expired. */
  onUnauthorized: () => void;
};

let auth: AuthHooks = { getToken: async () => null, onUnauthorized: () => {} };

/** Set once by the sign-in module, so this file stays free of Supabase. */
export function configureAuth(hooks: AuthHooks): void {
  auth = hooks;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await send(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** A file's bytes (the slides PDF), sent with the same sign-in as JSON calls. */
export async function apiFetchBytes(path: string): Promise<ArrayBuffer> {
  return (await send(path, {})).arrayBuffer();
}

/**
 * A POST answered with Server-Sent Events (the streamed chat reply): calls
 * onEvent for each event as it arrives and resolves when the stream ends.
 * Errors before the stream starts (401, 404…) throw an ApiError as usual.
 */
export async function apiStream(
  path: string,
  init: RequestInit,
  onEvent: (name: string, data: unknown) => void,
): Promise<void> {
  const response = await send(path, { ...init, headers: { Accept: "text/event-stream" } });
  if (!response.body) throw new ApiError("network_error", "The reply was cut off. Please try again.", 0);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = sseParser(onEvent);
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parser(value);
    }
  } catch {
    throw new ApiError("network_error", "The reply was cut off. Please try again.", 0);
  }
}

/** Feeds text chunks in; calls onEvent for each complete "event:/data:" block. */
export function sseParser(onEvent: (name: string, data: unknown) => void): (chunk: string) => void {
  let buffer = "";
  return (chunk) => {
    buffer += chunk.replace(/\r\n/g, "\n");
    let end: number;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let name = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) name = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
      }
      if (data.length) onEvent(name, JSON.parse(data.join("\n")));
    }
  };
}

/** Sends a request with the sign-in token; throws an ApiError unless it is OK. */
async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = await auth.getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  // FormData sets its own multipart boundary; anything else we send is JSON.
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  pending++;
  const timer = setTimeout(() => useUiStore.getState().setWaking(true), WAKING_AFTER_MS);
  try {
    response = await fetch(`${BASE_URL}/api/v1${path}`, { ...init, headers });
  } catch {
    throw new ApiError("network_error", "Can't reach the server. Please try again in a minute.", 0);
  } finally {
    clearTimeout(timer);
    if (--pending === 0) useUiStore.getState().setWaking(false);
  }

  if (response.status === 401) auth.onUnauthorized();
  if (!response.ok) throw await toApiError(response);
  return response;
}

/** Turns the backend's {"error": {code, message, details}} body into an ApiError. */
export async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body = await response.json();
    if (body?.error?.code) {
      return new ApiError(body.error.code, body.error.message, response.status, body.error.details);
    }
  } catch {
    // Not JSON (e.g. a proxy error page): fall through to a generic error.
  }
  return new ApiError("http_error", `Request failed (${response.status})`, response.status);
}

export const json = (body: unknown) => JSON.stringify(body);
