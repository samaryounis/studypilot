import { apiFetch, json } from "./client";
import type { AskRequest, AskResponse } from "./types";

export const ask = (body: AskRequest) =>
  apiFetch<AskResponse>("/ask", { method: "POST", body: json(body) });
