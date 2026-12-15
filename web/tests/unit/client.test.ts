import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiFetch } from "@/lib/api/client";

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
