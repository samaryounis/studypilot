import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiFetch, configureAuth } from "@/lib/api/client";

const respond = (status: number, body: unknown) =>
  vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));

afterEach(() => vi.unstubAllGlobals());

describe("apiFetch", () => {
  it("returns parsed JSON and prefixes the API path", async () => {
    const fetchMock = respond(200, [{ id: "c1" }]);
    vi.stubGlobal("fetch", fetchMock);
    await expect(apiFetch("/courses")).resolves.toEqual([{ id: "c1" }]);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/courses$/);
  });

  it("sends JSON bodies with a JSON content type", async () => {
    const fetchMock = respond(200, {});
    vi.stubGlobal("fetch", fetchMock);
    await apiFetch("/ask", { method: "POST", body: JSON.stringify({ question: "q" }) });
    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("leaves the content type of uploads to the browser", async () => {
    const fetchMock = respond(202, {});
    vi.stubGlobal("fetch", fetchMock);
    await apiFetch("/courses/c1/materials", { method: "POST", body: new FormData() });
    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get("Content-Type")).toBeNull();
  });

  it("turns the backend error shape into an ApiError", async () => {
    vi.stubGlobal("fetch", respond(404, { error: { code: "not_found", message: "Quiz not found" } }));
    const error = await apiFetch("/quizzes/x").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: "not_found", message: "Quiz not found", status: 404 });
  });

  it("falls back to a generic error for non-JSON failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502 })));
    await expect(apiFetch("/courses")).rejects.toMatchObject({ code: "http_error", status: 502 });
  });

  it("reports a network failure clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    await expect(apiFetch("/courses")).rejects.toMatchObject({ code: "network_error", status: 0 });
  });
});

describe("apiFetch with sign-in", () => {
  afterEach(() => configureAuth({ getToken: async () => null, onUnauthorized: () => {} }));

  it("sends the access token", async () => {
    configureAuth({ getToken: async () => "tok-123", onUnauthorized: () => {} });
    const fetchMock = respond(200, {});
    vi.stubGlobal("fetch", fetchMock);
    await apiFetch("/courses");
    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer tok-123");
  });

  it("sends no Authorization header when signed out", async () => {
    const fetchMock = respond(200, {});
    vi.stubGlobal("fetch", fetchMock);
    await apiFetch("/courses");
    expect((fetchMock.mock.calls[0][1].headers as Headers).has("Authorization")).toBe(false);
  });

  it("reports a 401 so the app can sign out", async () => {
    const onUnauthorized = vi.fn();
    configureAuth({ getToken: async () => "old", onUnauthorized });
    vi.stubGlobal("fetch", respond(401, { error: { code: "unauthorized", message: "Please sign in." } }));
    await expect(apiFetch("/courses")).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it("does not sign out on 403 (signed in, but not allowed)", async () => {
    const onUnauthorized = vi.fn();
    configureAuth({ getToken: async () => "t", onUnauthorized });
    vi.stubGlobal("fetch", respond(403, { error: { code: "forbidden", message: "No" } }));
    await expect(apiFetch("/courses")).rejects.toMatchObject({ status: 403 });
    expect(onUnauthorized).not.toHaveBeenCalled();
  });
});

describe("wake-up flag", () => {
  it("turns on for a slow request and off when it ends", async () => {
    vi.useFakeTimers();
    const { useUiStore } = await import("@/stores/uiStore");
    let finish!: (r: Response) => void;
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((r) => (finish = r))));
    const request = apiFetch("/courses");
    expect(useUiStore.getState().waking).toBe(false);
    await vi.advanceTimersByTimeAsync(6000);
    expect(useUiStore.getState().waking).toBe(true);
    finish(new Response("[]", { status: 200 }));
    await request;
    expect(useUiStore.getState().waking).toBe(false);
    vi.useRealTimers();
  });
});

describe("sseParser", () => {
  it("reads events split across chunks", async () => {
    const { sseParser } = await import("@/lib/api/client");
    const seen: [string, unknown][] = [];
    const feed = sseParser((name, data) => seen.push([name, data]));
    feed('event: token\ndata: {"text": "Hel');
    expect(seen).toEqual([]);
    feed('lo"}\n\nevent: reset\r\ndata: {}\r\n\r\nevent: done\ndata: {"ok": true}\n\n');
    expect(seen).toEqual([
      ["token", { text: "Hello" }],
      ["reset", {}],
      ["done", { ok: true }],
    ]);
  });
});

describe("streamMessage", () => {
  const sse = (body: string) =>
    vi.fn().mockResolvedValue(
      new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } }),
    );

  it("shows the text as it grows, starts over on reset, and returns the saved reply", async () => {
    const { streamMessage } = await import("@/lib/api/chat");
    vi.stubGlobal(
      "fetch",
      sse(
        'event: token\ndata: {"text": "Wrong"}\n\nevent: reset\ndata: {}\n\n' +
          'event: token\ndata: {"text": "No "}\n\nevent: token\ndata: {"text": "transitive"}\n\n' +
          'event: done\ndata: {"thread": {"id": "t1"}}\n\n',
      ),
    );
    const shown: string[] = [];
    const result = await streamMessage("t1", "q", undefined, (t) => shown.push(t));
    expect(shown).toEqual(["Wrong", "", "No ", "No transitive"]);
    expect(result).toEqual({ thread: { id: "t1" } });
  });

  it("throws the server's error event as an ApiError", async () => {
    const { streamMessage } = await import("@/lib/api/chat");
    vi.stubGlobal(
      "fetch",
      sse('event: error\ndata: {"code": "ai_unavailable", "message": "Busy"}\n\n'),
    );
    const error = await streamMessage("t1", "q", undefined, () => {}).catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: "ai_unavailable", message: "Busy" });
  });

  it("reports a stream that ends without a reply", async () => {
    const { streamMessage } = await import("@/lib/api/chat");
    vi.stubGlobal("fetch", sse('event: token\ndata: {"text": "Half"}\n\n'));
    const error = await streamMessage("t1", "q", undefined, () => {}).catch((e) => e);
    expect(error).toMatchObject({ code: "network_error" });
  });
});
