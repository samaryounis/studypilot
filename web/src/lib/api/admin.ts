import { apiFetch, json } from "./client";
import type { AccessGranted, AiUsageReport, AllowedUser, Me, PasswordReset } from "./types";

export const getMe = () => apiFetch<Me>("/me");

export const listAllowedUsers = () => apiFetch<AllowedUser[]>("/admin/users");

export const giveAccess = (email: string) =>
  apiFetch<AccessGranted>("/admin/users", { method: "POST", body: json({ email }) });

export const resetPassword = (email: string) =>
  apiFetch<PasswordReset>(`/admin/users/${encodeURIComponent(email)}/reset-password`, {
    method: "POST",
  });

export const removeAccess = (email: string) =>
  apiFetch<void>(`/admin/users/${encodeURIComponent(email)}`, { method: "DELETE" });

/** Who used the AI how much: the last `days` days, today included. */
export const getAiUsage = (days: number) =>
  apiFetch<AiUsageReport>("/admin/usage?days=" + days);
