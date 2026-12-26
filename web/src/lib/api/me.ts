import { apiFetch } from "./client";
import type { DataExport, Me, MeUpdate } from "./types";

/** Change my name, daily goal or time zone: only the fields sent change. */
export const updateMe = (body: MeUpdate) =>
  apiFetch<Me>("/me", { method: "PATCH", body: JSON.stringify(body) });

/** Everything the app keeps about me, as one JSON document. */
export const exportMyData = () => apiFetch<DataExport>("/me/export");

/** Delete my account and my data. Can't be undone. */
export const deleteMyAccount = () =>
  apiFetch<void>("/me", {
    method: "DELETE",
    body: JSON.stringify({ confirm: true }),
  });
